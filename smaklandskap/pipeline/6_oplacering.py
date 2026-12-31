"""Steg 6: flyttar öarna så att avståndet mellan dem speglar hur lika de är (MDS på öarnas medelegenskaper)."""
import json, sys, re, collections
import numpy as np
from sklearn.manifold import MDS
from scipy.linalg import orthogonal_procrustes
d = json.load(open(sys.argv[1])); V = d['viner']; n = len(V)
LF = d['lagen']['lika']['falt']; LC = d['lagen']['lika']['cl']
ö = np.array([LF[c]['t'] for c in LC]); namn = sorted(set(ö))
# egenskaper per ö
def aromer(v):
    t = (v[11] or '').lower()
    return [p.strip() for p in re.split(r',| och ', t.split('inslag av', 1)[1].split('.')[0])] if 'inslag av' in t else []
dr = collections.Counter(((v[6] or '').split(',')[0].strip()) for v in V); dr = [g for g, _ in dr.most_common(60) if g]
ar = collections.Counter(a for v in V for a in aromer(v)); ar = [a for a, _ in ar.most_common(80)]
def vek(idx):
    vs = [V[i] for i in idx]; prov = [v for v in vs if v[11]]
    typ = np.bincount([v[2] for v in vs], minlength=6) / len(vs)
    kraft = np.mean([v[13] for v in vs]) / 100
    alk = np.mean([v[9] or 12 for v in vs]) / 20
    söt = np.mean(['söt' in (v[11] or '').lower() or 'sött' in (v[7] or '').lower() for v in vs])
    g = np.array([np.mean([(v[6] or '').split(',')[0].strip() == x for v in vs]) for x in dr])
    a = np.array([np.mean([x in aromer(v) for v in prov]) if prov else 0 for x in ar])
    färg_ = np.mean([{0:1,1:0,2:.5,3:.25,4:.75,5:.3}[v[2]] for v in vs])
    bubbel = typ[3]; stark = typ[4]; övr = typ[5]
    return np.concatenate([[3 * färg_, 2.2 * bubbel, 3 * stark, 3 * övr, 1.5 * kraft, 1.5 * alk, 2 * söt], 1.2 * g / (np.linalg.norm(g) + 1e-9), 1.5 * a / (np.linalg.norm(a) + 1e-9)])
X = np.array([vek(np.where(ö == t)[0]) for t in namn])
D_ = np.linalg.norm(X[:, None] - X[None], axis=2)
p = MDS(2, dissimilarity='precomputed', random_state=3, n_init=8).fit_transform(D_)
# vrid till nuvarande läge (vitt upptill, rött nedtill) så kartan känns igen
for läge in ['lika']:
    L = d['lagen'][läge]; xy = np.array(L['xy'], float)
    cent = np.array([xy[ö == t].mean(0) for t in namn]); ext = {}
    for t in namn:
        m = xy[ö == t]; ext[t] = (m.max(0) - m.min(0)).max() / 2 + 1
    q = p - p.mean(0); c0 = cent - cent.mean(0)
    R, _ = orthogonal_procrustes(q, c0); q = q @ R
    q *= np.linalg.norm(c0) / np.linalg.norm(q)
    r = np.array([ext[t] for t in namn]); mål = q.copy()
    for it in range(3000):   # skjut isär överlapp, dra mot målet
        f = np.zeros_like(q)
        for a in range(len(q)):
            for b in range(a + 1, len(q)):
                dv = q[b] - q[a]; dist = np.linalg.norm(dv) + 1e-9; över = r[a] + r[b] + 0.12 * (r[a] + r[b]) - dist
                if över > 0: u = dv / dist; f[a] -= u * över / 2; f[b] += u * över / 2
        q += f + (mål - q) * 0.01
    flytt = {t: q[k] - c0[k] - 0 for k, t in enumerate(namn)}
    off = {t: (q[k] + cent.mean(0)) - cent[k] for k, t in enumerate(namn)}
    if läge == 'lika': off = {t: np.round(v) for t, v in off.items()}
    o_vin = np.array([off[t] for t in ö])
    L['xy'] = np.round(xy + o_vin, 2).tolist()
    if 'celler' in L:
        c = np.array(L['celler']).reshape(-1, 3); c[:, :2] += o_vin[c[:, 2]].astype(int); c[:, :2] -= c[:, :2].min(0)
        nyxy = np.array(L['xy']) - (np.array(L['xy']).min(0) - 0)  # justeras nedan
        L['celler'] = c.ravel().tolist()
    if 'former' in L:
        L['former'] = [[(np.array(a).reshape(-1, 2) + o_vin[i]).round(1).ravel().tolist() for a in yt] for i, yt in enumerate(L['former'])]
        gr = np.array(L['grupp']); go = {}
        for g in np.unique(gr): go[str(g)] = o_vin[np.where(gr == g)[0][0]]
        L['gpoly'] = {k: [(np.array(a).reshape(-1, 2) + go[k]).round(1).ravel().tolist() for a in v] for k, v in L['gpoly'].items()}
        nya = []
        for a in L['grovpoly']:
            P = np.array(a).reshape(-1, 2); cpt = P.mean(0); j = np.argmin(((xy - cpt) ** 2).sum(1)); nya.append((P + o_vin[j]).round(1).ravel().tolist())
        L['grovpoly'] = nya
    for rg in L['regioner']:
        j = np.argmin(((xy - [rg['x'], rg['y']]) ** 2).sum(1)); rg['x'] = round(rg['x'] + o_vin[j][0], 1); rg['y'] = round(rg['y'] + o_vin[j][1], 1)
    for f in L['falt']:
        if f['t'] in off: f['x'] = round(f['x'] + off[f['t']][0], 1); f['y'] = round(f['y'] + off[f['t']][1], 1)
# lika: xy följde inte min()-förskjutningen av celler – räkna om xy från cellerna
L = d['lagen']['lika']; c = np.array(L['celler']).reshape(-1, 3)
s = np.zeros((n, 2)); k = np.bincount(c[:, 2], minlength=n); np.add.at(s, c[:, 2], c[:, :2]); nx = s / np.maximum(k, 1)[:, None]
delta = nx - np.array(L['xy'])
dd = np.median(delta, 0)
L['xy'] = np.round(nx, 2).tolist()
for rg in L['regioner']: rg['x'] = round(rg['x'] + dd[0], 1); rg['y'] = round(rg['y'] + dd[1], 1)
for f in L['falt']: f['x'] = round(f['x'] + dd[0], 1); f['y'] = round(f['y'] + dd[1], 1)
# skriv ut närmaste grannö för kontroll
for k_, t in enumerate(namn):
    o = np.argsort(D_[k_])[1:3]; print(t, '→', [namn[j] for j in o])
json.dump(d, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))
