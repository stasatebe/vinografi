"""Steg 1: egenskaper, kategorier och placering (UMAP) för alla viner.
Användning: python 1_placering.py sortiment.xlsx s1.json - 2026-10-13"""
import re, sys, json, unicodedata
import numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn.neighbors import NearestNeighbors, KNeighborsRegressor
from sklearn.cluster import HDBSCAN
from scipy.linalg import orthogonal_procrustes
import umap

src, out = sys.argv[1], sys.argv[2]
df = pd.read_excel(src)
TYPER = ['Rött vin', 'Vitt vin', 'Rosévin', 'Mousserande vin', 'Starkvin', 'Övrigt']
df['ursprungstyp'] = df.categoryLevel2
kärna = df[df.categoryLevel2.isin(TYPER[:5])]
första = lambda g: g.split(',')[0].strip().lower() if isinstance(g, str) and g.strip() else None
druvtyp = kärna.assign(d=kärna.grapes.map(första)).dropna(subset=['d']).groupby('d').categoryLevel2.agg(lambda x: x.value_counts().index[0])
def typ6(r):
    if r.categoryLevel2 in TYPER[:5]:
        return r.categoryLevel2
    if r.categoryLevel2 == 'Vinlåda':
        t = (str(r.productNameBold) + ' ' + str(r.productNameThin)).lower()
        hit = [typ for typ, p in [('Rött vin', r'röd|rött|valpolicella|barolo|rioja'), ('Vitt vin', r'\bvit|vita\b'),
               ('Mousserande vin', r'mousserande|champagne|bubbl|petnat|crémant|cava'), ('Rosévin', r'rosé')] if re.search(p, t)]
        if len(hit) == 1:
            return hit[0]
        return druvtyp.get(första(r.grapes), 'Övrigt')
    return 'Övrigt'
df['categoryLevel2'] = df.apply(typ6, axis=1)
df = df.reset_index(drop=True)
print(df.categoryLevel2.value_counts().to_dict())
n = len(df)
print(n, 'viner')

# ---------- Smaktext ----------
STRUKT = ['nyanserad', 'balanserad', 'fruktig', 'kryddig', 'frisk', 'blommig', 'söt', 'halvtorr',
          'fatkaraktär', 'sötma', 'mineralisk', 'rostad', 'smakrik', 'ungdomlig', 'mogen', 'bärig',
          'druvig', 'örtig', 'fyllig', 'stram', 'mustig']

def tokens(t):
    if not isinstance(t, str):
        return ''
    t = t.lower().strip().rstrip('.')
    head, _, aroma = t.partition('inslag av')
    out = []
    for w in STRUKT:
        for m in re.finditer(r'(mycket |något |liten )?' + w, head):
            mod = (m.group(1) or '').strip()
            out += ['S_' + w] * {'mycket': 3, 'något': 1, 'liten': 1}.get(mod, 2)
    for p in re.split(r',| och ', aroma):
        p = p.strip()
        if p:
            out += ['A_' + p.replace(' ', '_'), 'A_' + p.split()[-1]]
    return ' '.join(out)

har_smak = df.taste.notna().values
tok = df.taste.map(tokens)
tf = TfidfVectorizer(token_pattern=r'\S+', min_df=8, sublinear_tf=True)
Xt_full = tf.fit_transform(tok[har_smak])
svd = TruncatedSVD(40, random_state=0)
Tsmak = normalize(svd.fit_transform(Xt_full))
print('smakord:', len(tf.vocabulary_))

# ---------- Övriga egenskaper ----------
def onehot(s, minn=1):
    vc = s.value_counts()
    keep = vc[vc >= minn].index
    return pd.get_dummies(s.where(s.isin(keep))).astype(float).values

def ren(s):
    return unicodedata.normalize('NFKC', str(s)).strip().lower()

druvor = df.grapes.fillna('').map(lambda g: [ren(x) for x in g.split(',') if x.strip()])
dv = pd.Series([d for ds in druvor for d in ds]).value_counts()
dlista = list(dv[dv >= 8].index)
di = {d: i for i, d in enumerate(dlista)}
G = np.zeros((n, len(dlista)))
for r, ds in enumerate(druvor):
    for k, d in enumerate(ds):
        if d in di:
            G[r, di[d]] += 1.0 / (k + 1)   # första druvan väger mest
G = normalize(G)

K = onehot(df.categoryLevel2)
S = onehot(df.categoryLevel3.fillna('?'), 10)
L = normalize(np.hstack([onehot(df.country.fillna('?'), 5), 0.7 * onehot(df.originLevel1.fillna('?'), 10)]))
namn = (df.productNameBold.fillna('') + ' ' + df.productNameThin.fillna('')).str.lower()
SÖTORD = {'söt': r'demi-sec|doux|moelleux|auslese|spätlese|beerenauslese|tba|sauternes|tokaji|late harvest|dolce|amabile|sweet',
          'torr': r'extra brut|brut nature|zero dosage|pas dosé|trocken|\bsec\b|dry'}
N = np.array([[bool(re.search(p, x)) for p in SÖTORD.values()] for x in namn], dtype=float)
A = ((df.alcoholPercentage - df.alcoholPercentage.mean()) / df.alcoholPercentage.std()).clip(-3, 3).values[:, None]
P = np.log(df.price.clip(30, 20000))
P = ((P - P.mean()) / P.std()).values[:, None]

# ---------- Uppskatta smak för oprovade ----------
Övr = np.hstack([2 * K, 1.5 * G, S, 0.7 * L, N, 0.5 * A, 0.4 * P])
knn = KNeighborsRegressor(n_neighbors=15, weights='distance').fit(Övr[har_smak], Tsmak)
T = np.zeros((n, Tsmak.shape[1]))
T[har_smak] = Tsmak
T[~har_smak] = normalize(knn.predict(Övr[~har_smak]))

# ---------- Rutnät ----------
def rutnät(emb, fast=False):
    # skala så att ungefär 55 % av vinerna får en egen ruta direkt, resten flyttas till närmaste lediga
    if fast:
        m = 1.0
    lo, hi = (1.0, 1.0) if fast else (0.5, 50.0)
    for _ in range(0 if fast else 30):
        m = (lo + hi) / 2
        u = len({(int(round(x * m)), int(round(y * m))) for x, y in emb})
        lo, hi = (m, hi) if u < 0.42 * len(emb) else (lo, m)
    p = emb * m
    täthet = NearestNeighbors(n_neighbors=12).fit(p).kneighbors(p)[0][:, -1]
    R = 80
    off = sorted(((dx, dy) for dx in range(-R, R + 1) for dy in range(-R, R + 1)), key=lambda o: o[0] ** 2 + o[1] ** 2)
    upptagen, ut = set(), np.zeros((len(p), 2), int)
    for i in np.argsort(täthet):          # tätast först – kärnorna blir kompakta
        cx, cy = int(round(p[i, 0])), int(round(p[i, 1]))
        for dx, dy in off:
            c = (cx + dx, cy + dy)
            if c not in upptagen:
                upptagen.add(c); ut[i] = c
                break
    ut -= ut.min(0)
    print('rutnät', ut.max(0) + 1, 'skala', round(m, 2))
    return ut

# ---------- Kraft: lätt & ungt -> kraftigt & moget ----------
KRAFT = [(r'mycket frisk', -2.5), (r'\bfrisk', -1.5), (r'\blätt', -1.5), (r'ungdomlig', -1), (r'citrus|citron|lime|grapefrukt', -1),
         (r'gröna äpplen|krusbär|mineral|stenig|flinta', -1), (r'blommig', -0.5), (r'jordgubb|hallon|röda vinbär|tranbär', -0.6),
         (r'fyllig', 2), (r'smakrik', 1.5), (r'mustig', 2), (r'kryddig', 0.8), (r'fatkaraktär', 1.5),
         (r'choklad|kaffe|tobak|lakrits|läder|ceder|rostad|kola|knäck|toffee', 1),
         (r'vanilj|smör|nötter|mandel|honung|marmelad|torkad|russin|fikon|katrinplommon|dadlar', 1),
         (r'mörka|svarta vinbär|björnbär|plommon', 0.7), (r'\bsöt|sötma', 1), (r'mogen|mognad|utvecklad', 1)]
def kraftpoäng(t):
    t = t.lower()
    return sum(w for p, w in KRAFT if re.search(p, t))
råkraft = np.zeros(n)
råkraft[har_smak] = [kraftpoäng(t) for t in df.taste[har_smak]]
råkraft += 0.35 * (df.alcoholPercentage.values - 12.5)
kraft = np.zeros(n)
for t in TYPER:            # percentil inom typen, bland provade
    m = (df.categoryLevel2 == t).values
    mp = m & har_smak
    if mp.sum() < 5:
        continue
    ref_ = np.sort(råkraft[mp])
    kraft[mp] = np.searchsorted(ref_, råkraft[mp], side='right') / len(ref_)
    mo = m & ~har_smak
    if mo.any():
        reg = KNeighborsRegressor(n_neighbors=15, weights='distance').fit(Övr[mp], kraft[mp])
        kraft[mo] = reg.predict(Övr[mo])

# ---------- Tre viktningar ----------
VIKT = {
    'smak':  dict(T=3.0, K=2.0, G=1.0, S=1.0, L=0.3, N=1.0, A=0.6, P=0.4),
}
block = dict(T=T, K=K, G=G, S=S, L=L, N=N, A=A, P=P)
lägen, ref = {}, None
for läge, w in VIKT.items():
    X = np.hstack([w[k] * block[k] for k in block])
    # grannar i den mångdimensionella rymden
    nn = NearestNeighbors(n_neighbors=60).fit(X)
    _, idx = nn.kneighbors(X)
    lik, bill = [], []
    pr = df.price.values
    typ = df.categoryLevel2.values
    for i in range(n):
        c = [j for j in idx[i, 1:] if typ[j] == typ[i]]
        lik.append([int(j) for j in c[:5]])
        b = [j for j in c if pr[j] <= pr[i] * 0.8]
        bill.append(int(b[0]) if b else -1)

    # ---------- Stil per vin: Systembolagets, annars uppskattad från närmaste klassade ----------
    MOUSS = {'Torrt vitt': 'TORRT MOUSSERANDE', 'Rosé': 'ROSÉ MOUSSERANDE', 'Halvtorrt vitt': 'HALVTORRT MOUSSERANDE',
             'Rött': 'RÖTT MOUSSERANDE', 'Smaksatt': 'SMAKSATT MOUSSERANDE', 'Fruktvin': 'SMAKSATT MOUSSERANDE'}
    SÖTT = {'Rött vin': 'SÖTT RÖTT', 'Vitt vin': 'SÖTT VITT', 'Mousserande vin': 'SÖTT MOUSSERANDE'}
    def sbstil(r):
        t, s3 = r.categoryLevel2, r.categoryLevel3
        if t == 'Övrigt': return 'ÖVRIGT'
        if not isinstance(s3, str): return None
        if s3 == 'Sött': return SÖTT.get(t, 'SÖTT')
        if t == 'Mousserande vin': return MOUSS.get(s3, s3.upper())
        if t == 'Rosévin' and s3 == 'Fruktigt & Smakrikt': return 'FRUKTIG ROSÉ'
        if t == 'Rosévin' and s3 == 'Friskt & Bärigt': return 'FRISK & BÄRIG ROSÉ'
        return s3.upper()
    stil = np.array([sbstil(r) for r in df.itertuples()], dtype=object)
    känd = np.array([s is not None for s in stil])
    from sklearn.neighbors import KNeighborsClassifier
    for t in TYPER:
        m = typ == t
        tr = m & känd & np.array([s is not None and not s.startswith('SÖT') for s in stil])
        o = m & ~känd
        if o.any():
            if tr.sum() == 0:
                stil[o] = t.upper(); continue
            kn = KNeighborsClassifier(n_neighbors=min(15, int(tr.sum())), weights='distance').fit(X[tr], stil[tr])
            stil[o] = kn.predict(X[o])
    print(pd.Series(stil).value_counts().to_dict())

    # ---------- Försäljning 2025 ----------
    # Valfri: Systembolagets artikellista med försäljning (header på rad 5). Används inte i kartan.
    if len(sys.argv) > 3 and sys.argv[3] != '-':
        sälj = pd.read_excel(sys.argv[3], header=4)
        sälj = sälj.groupby(sälj.Artnr.astype(str))['Försäljning i liter'].sum()
        liter = df.productNumber.astype(str).map(sälj).fillna(0).clip(lower=0).values
        har_sälj = df.productNumber.astype(str).isin(sälj.index).values
    else:
        liter = np.zeros(len(df)); har_sälj = np.zeros(len(df), bool)

    # ---------- Öar: en per stil i en ormlinje ----------
    RADER = [
        ['TORRT MOUSSERANDE', 'ROSÉ MOUSSERANDE', 'HALVTORRT MOUSSERANDE', 'RÖTT MOUSSERANDE', 'SMAKSATT MOUSSERANDE', 'SÖTT MOUSSERANDE'],
        ['SÖTT VITT', 'FYLLIGT & SMAKRIKT', 'DRUVIGT & BLOMMIGT', 'LÄTT & AVRUNDAT', 'FRISKT & FRUKTIGT'],
        ['FRISK & BÄRIG ROSÉ', 'FRUKTIG ROSÉ', 'MJUKT & BÄRIGT', 'FRUKTIGT & SMAKRIKT', 'KRYDDIGT & MUSTIGT', 'STRAMT & NYANSERAT', 'SÖTT RÖTT'],
        ['SHERRY & MONTILLA', 'MADEIRA', 'PORTVIN', 'ÖVRIGT STARKVIN', 'ÖVRIGT'],
    ]
    BAKLÄNGES = {2}
    ordning = [s for r in RADER for s in r]
    for s_ in sorted(set(stil) - set(ordning)):
        RADER[-1].append(s_); ordning.append(s_)
    närv = [s_ for s_ in ordning if (stil == s_).any()]
    grupper = {s_: k for k, s_ in enumerate(närv)}
    cl = [grupper[s_] for s_ in stil]
    # lokal layout inom varje ö (druvor väger tyngre här)
    Xö = np.hstack([X, 1.0 * G])
    lokal = {}
    for s_ in närv:
        m = np.where(stil == s_)[0]
        if len(m) >= 25:
            e = umap.UMAP(n_neighbors=min(30, len(m) - 1), min_dist=0.6, random_state=42).fit_transform(Xö[m])
        else:
            e = np.random.default_rng(0).normal(size=(len(m), 2))
        e = e - e.mean(0)
        lokal[s_] = (m, e / (np.sqrt((e ** 2).sum(1).mean()) + 1e-9))
    # avstånd mellan grannöar efter hur olika de är (druvor + smak)
    cent = {s_: normalize(Xö[stil == s_].mean(0, keepdims=True))[0] for s_ in närv}
    def olikhet(a, b): return 1 - float(cent[a] @ cent[b])
    par = [olikhet(a, b) for rad in RADER for a, b in zip([x for x in rad if x in cent], [x for x in rad if x in cent][1:])]
    dmin, dmax = min(par), max(par)
    def glapp(a, b): return 3 + 14 * (olikhet(a, b) - dmin) / (dmax - dmin + 1e-9)

    def layout(celler):
        """celler[i] = antal rutor för vin i. Returnerar (lista med (x, y, i), ankare per vin)."""
        radie, pos = {}, {}
        for s_ in närv:
            m, e = lokal[s_]
            radie[s_] = np.sqrt(1.4 * celler[m].sum() / np.pi)
        y = 0.0; placerat = []; bredd = []
        for ri, rad in enumerate(RADER):
            rr = [s_ for s_ in rad if s_ in radie]
            if not rr: continue
            h = max(radie[s_] for s_ in rr); x = 0.0; plats = []
            for k, s_ in enumerate(rr):
                if k: x += glapp(rr[k - 1], s_)
                x += radie[s_]; plats.append((s_, x)); x += radie[s_]
            placerat.append((plats, y + h, x, ri in BAKLÄNGES)); bredd.append(x)
            y += 2 * h + 7
        B = max(bredd)
        punkter, ägare = [], []
        rng = np.random.default_rng(1)
        for plats, cy, w, bak in placerat:
            for s_, cx in plats:
                if bak: cx = w - cx
                m, e = lokal[s_]
                c0 = np.array([cx + (B - w) / 2, cy])
                for i, p in zip(m, e * radie[s_] * 0.62 + c0):
                    k = int(celler[i]); rr = np.sqrt(k / np.pi) * 0.7
                    for _ in range(k):
                        a = rng.uniform(0, 2 * np.pi); d = rr * np.sqrt(rng.uniform())
                        punkter.append(p + [d * np.cos(a), d * np.sin(a)]); ägare.append(i)
        g = rutnät(np.array(punkter), fast=True)
        ägare = np.array(ägare)
        ankare = np.zeros((n, 2))
        np.add.at(ankare, ägare, g); ankare /= np.bincount(ägare, minlength=n)[:, None]
        fält = []
        for s_ in närv:
            m = np.where(stil == s_)[0]
            fält.append(dict(x=round(float(np.median(ankare[m, 0])), 2), y=round(float(np.median(ankare[m, 1])), 2),
                             n=int(len(m)), t=s_, typ=int(pd.Series(typ[m]).map(TYPER.index).mode()[0]), s=True))
        return np.column_stack([g, ägare]).astype(int).ravel().tolist(), np.round(ankare, 2).tolist(), fält

    lika = np.ones(n, int)
    c_, a_, f_ = layout(lika)
    lägen['lika'] = dict(celler=c_, xy=a_, falt=f_, lik=lik, bill=bill, cl=cl)
def s(v):
    return None if pd.isna(v) else v
viner = [[s(r.productNameBold), s(r.productNameThin), TYPER.index(r.categoryLevel2), float(r.price),
          s(r.country), s(r.originLevel1), s(r.grapes), s(r.categoryLevel3),
          None if pd.isna(r.vintage) else int(r.vintage), float(r.alcoholPercentage),
          str(r.productNumber), s(r.taste.strip()) if isinstance(r.taste, str) else None,
          s(r.assortmentText), int(round(kraft[r.Index] * 100)), s(r.ursprungstyp), round(float(liter[r.Index]), 1) if har_sälj[r.Index] else None]
         for r in df.itertuples()]
json.dump(dict(viner=viner, lagen=lägen, uttag=sys.argv[4] if len(sys.argv) > 4 else ''), open(out, 'w'), ensure_ascii=False, separators=(',', ':'))
print('klart')
