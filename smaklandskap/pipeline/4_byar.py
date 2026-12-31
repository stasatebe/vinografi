"""Steg 4: nivå 3: byar inom varje grupp, namn efter vanligaste arom (unik inom gruppen, skild från överliggande namn)."""
import json, sys, re, collections
import numpy as np
from sklearn.cluster import KMeans
d = json.load(open(sys.argv[1])); V = d['viner']
grupp = np.array(d['lagen']['lika']['grupp'])
lxy = np.array(d['lagen']['lika']['xy'], float)
liter = np.array([v[15] or 0 for v in V], float)
def aromer(v):
    t = (v[11] or '').lower()
    if 'inslag av' not in t: return []
    t = t.split('inslag av', 1)[1].split('.')[0]
    return list(dict.fromkeys(p.strip() for p in re.split(r',| och ', t) if len(p.strip()) > 3))
A = [aromer(v) for v in V]
namn_g = {r['id']: r['t'].lower() for r in d['lagen']['lika']['regioner'] if r['niv'] == 2}
grov = np.array(d['lagen']['lika']['grov'])
namn_r = {r['id']: r['t'].lower() for r in d['lagen']['lika']['regioner'] if r['niv'] == 1}
nya = {'lika': []}
for g in np.unique(grupp):
    idx = np.where(grupp == g)[0]
    if len(idx) < 8: continue
    k = int(np.clip(len(idx) // 10, 2, 8))
    lab = KMeans(k, n_init=4, random_state=0).fit_predict(lxy[idx])
    upptagna = {namn_g.get(int(g), ''), namn_r.get(int(grov[idx[0]]), '')}
    for c in sorted(range(k), key=lambda c: -(lab == c).sum()):
        sub = idx[lab == c]; prov = [i for i in sub if A[i]]
        if len(prov) < 2: continue
        cnt = collections.Counter(a for i in prov for a in A[i])
        val = next((v for v, n in cnt.most_common() if v not in upptagna and n / len(prov) >= 0.3), None)
        if not val: continue
        upptagna.add(val); t = val[0].upper() + val[1:]
        typ = collections.Counter(V[i][2] for i in sub).most_common(1)[0][0]
        for läge, xy, w in [('lika', lxy, np.ones(len(sub)))]:
            p = xy[sub]; cx, cy = (p * w[:, None]).sum(0) / w.sum()
            nya[läge].append(dict(niv=3, id=-1, t=t, p=1, typ=int(typ), x=round(float(cx), 1), y=round(float(cy), 1),
                                  w=round(float(np.ptp(p[:, 0]) + 1), 1), h=round(float(np.ptp(p[:, 1]) + 1), 1), a=float(w.sum())))
for läge in nya: d['lagen'][läge]['regioner'] += nya[läge]
print('byar', len(nya['lika']))
json.dump(d, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))
