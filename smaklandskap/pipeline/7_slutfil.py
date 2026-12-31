"""Steg 7: lägger till producent, tar bort det sidan inte använder och avrundar. Ger landskap.json.
Användning: python 7_slutfil.py s6.json sortiment.xlsx landskap.json [data.js]
Med data.js (världskartans data) får varje vin samma producent, land, plats och lanseringsdatum som på världskartan."""
import json, re, sys
import pandas as pd
d = json.load(open(sys.argv[1]))
df = pd.read_excel(sys.argv[2])
prod = dict(zip(df.productNumber.astype(str), df.producerName.fillna('')))
världen = {}
d['producenter'] = []
if len(sys.argv) > 4:
    s = open(sys.argv[4], encoding='utf-8').read()
    P = json.loads(re.search(r'const PRODUCERS = (\[.*?\]);\s*\n', s, re.S).group(1))
    for k, p in enumerate(P):
        d['producenter'].append([p['name'], p['country'], round(p['lat'], 5), round(p['lon'], 5)])
        for w in p['wines']:
            världen[str(w['varunr'])] = (k, w.get('lanserad'))
for v in d['viner']:
    while len(v) < 16: v.append(None)
    del v[16:]
    k, lans = världen.get(str(v[10]), (-1, None))
    v += [prod.get(v[10], ''), k, lans]   # 16 producent, 17 index i producenter, 18 lanserad
d['lagen'].pop('mosaik', None)
L = d['lagen']['lika']
for k in ['bill']: L.pop(k, None)
L['xy'] = [[round(x, 1), round(y, 1)] for x, y in L['xy']]
json.dump(d, open(sys.argv[3], 'w'), ensure_ascii=False, separators=(',', ':'))
