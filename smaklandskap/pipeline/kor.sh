#!/bin/sh
# Bygger landskap.json från Systembolagets sortiment.
# Användning: sh kor.sh sortiment.xlsx 2026-10-13 [../data.js]
set -e
X="$1"; DATUM="$2"; D=$(dirname "$0"); T=$(mktemp -d)
python "$D/1_placering.py" "$X" "$T/s1.json" - "$DATUM"
python "$D/2_grupper.py"   "$T/s1.json" "$T/s2.json"
python "$D/3_regioner.py"  "$T/s2.json" "$T/s3.json"
python "$D/4_byar.py"      "$T/s3.json" "$T/s4.json"
python "$D/5_namnplats.py" "$T/s4.json" "$T/s5.json"
python "$D/6_oplacering.py" "$T/s5.json" "$T/s6.json"
python "$D/7_slutfil.py"   "$T/s6.json" "$X" landskap.json "${3:-../data.js}"
rm -rf "$T"
