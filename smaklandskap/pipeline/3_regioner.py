"""Steg 3: smakregioner i två nivåer. Grova regioner (alltid synliga) och finare delregioner (vid inzoomning).
Inget aromnamn upprepas inom samma ö."""
import json, sys, re, collections
import numpy as np
from sklearn.cluster import KMeans
from shapely.geometry import Polygon
from shapely.ops import unary_union
d = json.load(open(sys.argv[1])); V = d['viner']; n = len(V)
grupp = np.array(d['lagen']['mosaik']['grupp']); öv = np.array(d['lagen']['lika']['cl'])
lxy = np.array(d['lagen']['lika']['xy'], float); gp = d['lagen']['mosaik']['gpoly']
def aromer(v):
    t = (v[11] or '').lower()
    if 'inslag av' not in t: return []
    t = t.split('inslag av', 1)[1].split('.')[0]
    return list(dict.fromkeys(p.strip() for p in re.split(r',| och ', t) if len(p.strip()) > 3))
A = [aromer(v) for v in V]
def kandidater(idx, provö, ci):
    prov = [i for i in idx if A[i]]
    if len(prov) < 3: return []
    c = collections.Counter(a for i in prov for a in A[i]); ut = []
    for val, k in c.most_common(25):
        sh = k / len(prov); lift = sh / (ci[val] / len(provö))
        if sh >= 0.3: ut.append((sh, val))
    return sorted(ut, reverse=True)
def stor(s): return s[0].upper() + s[1:]
def poly(a): return Polygon(np.array(a).reshape(-1, 2))
grov = np.full(n, -1); reg = []; gid_grov = {}; rid = 0
for ö in np.unique(öv):
    m = np.where(öv == ö)[0]; provö = [i for i in m if A[i]]
    ci = collections.Counter(a for i in provö for a in A[i])
    gids = sorted(set(grupp[m]))
    cent = np.array([lxy[grupp == g].mean(0) for g in gids]); storlek = np.array([(grupp == g).sum() for g in gids])
    k1 = int(np.clip(round(len(gids) / 4), 1, 8))
    lab = KMeans(k1, n_init=6, random_state=0).fit_predict(cent, sample_weight=storlek) if k1 > 1 else np.zeros(len(gids), int)
    använda = set(); grova = []
    ordning = sorted(range(k1), key=lambda r: -storlek[lab == r].sum())
    for r in ordning:
        gs = [gids[j] for j in range(len(gids)) if lab[j] == r]
        idx = np.where(np.isin(grupp, gs))[0]
        andel = sum(1 for i in idx if A[i]) / len(idx)
        if andel < 0.15: namn = 'Outforskat'; provad = 0
        else:
            namn = next((v for _, v in kandidater(idx, provö, ci) if v not in använda), None); provad = 1
            if namn: använda.add(namn); namn = stor(namn)
        for g in gs: gid_grov[g] = rid
        grov[idx] = rid
        grova.append((rid, namn, provad, idx, gs)); rid += 1
    # finnivå: varje grupp, unikt inom ön och skilt från de grova namnen
    for r_id, rnamn, rprov, ridx, gs in grova:
        if len(gs) < 2 or not rprov: continue
        lokala = {(rnamn or "").lower()}
        for g in sorted(gs, key=lambda g: -(grupp == g).sum()):
            idx = np.where(grupp == g)[0]
            if sum(1 for i in idx if A[i]) / len(idx) < 0.15: continue
            namn = next((v for _, v in kandidater(idx, provö, ci) if v not in lokala), None)
            if not namn: continue
            lokala.add(namn)
            reg.append(dict(niv=2, id=int(g), t=stor(namn), p=1, idx=idx, gs=[g]))
    for r_id, rnamn, rprov, ridx, gs in grova:
        if rnamn: reg.append(dict(niv=1, id=int(r_id), t=rnamn, p=rprov, idx=ridx, gs=gs))
ut = {'lika': []}
gränser = {}
for r in reg:
    idx = r['idx']; typ = collections.Counter(V[i][2] for i in idx).most_common(1)[0][0]
    x, y = lxy[idx].mean(0)
    ut['lika'].append(dict(niv=r['niv'], id=r['id'], t=r['t'], p=r['p'], typ=int(typ), x=round(float(x), 1), y=round(float(y), 1),
                           w=round(float(np.ptp(lxy[idx, 0]) + 1), 1), h=round(float(np.ptp(lxy[idx, 1]) + 1), 1), a=float(len(idx))))
L = d['lagen']['lika']; L['regioner'] = ut['lika']; L['grov'] = grov.tolist(); L['grupp'] = grupp.tolist()
print('grova', sum(1 for r in reg if r['niv'] == 1), 'fina', sum(1 for r in reg if r['niv'] == 2))
# kontroll: dubbletter inom ö
c = collections.Counter((öv[r['idx'][0]], r['t']) for r in reg if r['t'] != 'Outforskat' and r['niv'] == 1)
print('dubbletter', [k for k, v in c.items() if v > 1][:5])
json.dump(d, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))
