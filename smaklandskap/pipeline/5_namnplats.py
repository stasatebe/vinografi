"""Steg 5: flyttar varje smaknamn till en bit som faktiskt har aromen."""
import json, sys, re
import numpy as np
d = json.load(open(sys.argv[1])); V = d['viner']
txt = [(v[11] or '').lower() for v in V]
liter = np.array([v[15] or 0 for v in V], float)
typ = np.array([v[2] for v in V])
ändrat = 0; saknas = 0
for läge in ['lika']:
    xy = np.array(d['lagen'][läge]['xy'], float)
    for r in d['lagen'][läge]['regioner']:
        if not r['p']: continue
        a = r['t'].lower()
        rad = max(r['w'], r['h']) / 2 + 1
        dist = np.hypot(xy[:, 0] - r['x'], xy[:, 1] - r['y'])
        kand = np.where((dist < rad) & (typ == r['typ']) & np.array([a in t for t in txt]))[0]
        if not len(kand): saknas += 1; continue
        if läge == 'mosaik':
            j = kand[np.argmax(liter[kand] / (1 + dist[kand] / rad))]
        else:
            j = kand[np.argmin(dist[kand])]
        r['x'], r['y'] = round(float(xy[j, 0]), 1), round(float(xy[j, 1]), 1); ändrat += 1
print('flyttade', ändrat, 'utan träff', saknas)
json.dump(d, open(sys.argv[2], 'w'), ensure_ascii=False, separators=(',', ':'))
