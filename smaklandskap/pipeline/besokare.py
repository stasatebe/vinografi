"""Gör besokare.json av besokare.xlsx (besökarnas godkända smakbeskrivningar).
Användning: python besokare.py besokare.xlsx besokare.json
Kolumner: Artikelnummer, Vin, Beskrivning, Namn, Datum, Lätt eller kraftigt, Kategori.
Rader utan beskrivning hoppas över."""
import json, sys, datetime
import pandas as pd
MÅN = ['jan', 'feb', 'mar', 'apr', 'maj', 'jun', 'jul', 'aug', 'sep', 'okt', 'nov', 'dec']
df = pd.read_excel(sys.argv[1], dtype={'Artikelnummer': str})
ut = {}
for r in df.itertuples(index=False):
    text = str(r.Beskrivning).strip() if pd.notna(r.Beskrivning) else ''
    nr = str(r.Artikelnummer).strip().removesuffix('.0') if pd.notna(r.Artikelnummer) else ''
    if not text or not nr:
        continue
    d = r.Datum
    if isinstance(d, (datetime.date, pd.Timestamp)):
        d = f'{MÅN[d.month - 1]} {d.year}'
    ut.setdefault(nr, []).append({'namn': str(r.Namn).strip() if pd.notna(r.Namn) else '',
                                  'datum': str(d) if pd.notna(d) else '', 'text': text})
json.dump(ut, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
print(f'Besökarnas beskrivningar: {sum(map(len, ut.values()))} på {len(ut)} viner')
