"""Steg 2: delar varje ö i grupper av lika viner (k-medelvärden). Behövs för smakregionerna."""
import json, sys
import numpy as np
from sklearn.cluster import KMeans
d = json.load(open(sys.argv[1])); V = d['viner']; L = d['lagen']['lika']
xy = np.array(L['xy'], float); cl = np.array(L['cl']); grupp = np.full(len(V), -1); g0 = 0
for k in range(cl.max() + 1):
    m = np.where(cl == k)[0]
    if not len(m): continue
    p = xy[m] - xy[m].mean(0); p /= (np.sqrt((p ** 2).sum(1).mean()) + 1e-9)
    nk = max(1, min(40, int(round(np.sqrt(len(m)) / 1.5))))
    lab = KMeans(nk, n_init=4, random_state=0).fit_predict(p) if nk > 1 else np.zeros(len(m), int)
    for g in np.unique(lab): grupp[m[lab == g]] = g0; g0 += 1
L['grupp'] = grupp.tolist()
d['lagen']['mosaik'] = dict(grupp=L['grupp'], gpoly={})   # regionstegen läser härifrån
json.dump(d, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))
print(g0, 'grupper')
