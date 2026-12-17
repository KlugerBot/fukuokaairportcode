"""
Export ALL Fukuoka December 2026 flights to a single flat CSV that the BlueSky
simulation reads. Run this ONCE to produce the data file.

Output: <base dir>/fukuoka_flights.csv  with columns:
    flight_no, movement, sector, route, iata, fuk_time, wake, icao_type
where movement = DEP/ARR, sector = DOM/INT, wake = H/M (ICAO legacy WTC) and
icao_type = ICAO aircraft type designator (e.g. B738, B789, A333, AT46).

The aircraft types are INFERRED from published airline fleet data by the
documented rules in src/aircraft_types.py (the timetable itself does not print
equipment). They are the same types shown in output/fukuoka_flights_dec2026.xlsx.
The simulation derives the ICAO 7-group wake class (WTG/eWTS), approach speed
and runway-occupancy class from icao_type.
"""

import csv, os, re

# --- base directory: your Windows thesis dir if present, else this folder ---
BASE_DIR = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)
if not os.path.isdir(BASE_DIR):
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # portable fallback
OUT_CSV = os.path.join(BASE_DIR, "fukuoka_flights.csv")

# the timetable + classifier live in src/ -- add it to the import path so this
# script runs from anywhere (repo root, base dir, etc.) without cd'ing into src
import sys
_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(_HERE, "src"))

from flight_data import build_flights           # the transcribed Dec 2026 timetable
from aircraft_types import assign_type          # fleet-based type + wake classifier

rows = []
for f in build_flights(include_cancelled=False, daily_only=True):
    icao, wake = assign_type(f.flight_no, f.sector, f.iata)  # e.g. ("B738", "M")
    rows.append([f.flight_no, f.movement, f.sector, f.route, f.iata, f.fuk_time, wake, icao])

rows.sort(key=lambda r: r[5])                    # sort by time at FUK
with open(OUT_CSV, "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh)
    w.writerow(["flight_no", "movement", "sector", "route", "iata", "fuk_time", "wake", "icao_type"])
    w.writerows(rows)

print(f"Wrote {OUT_CSV}  ({len(rows)} flights)")
