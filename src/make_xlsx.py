"""
Generate an Excel workbook (.xlsx) of ALL Fukuoka December 2026 flights.

Sheets:
  1. "All Flights"   - one row per movement (the clean, machine-readable form).
  2. "Domestic"      - domestic movements only.
  3. "International"  - international movements only.
  4. "Hourly"        - HOUR | DEPARTURE | ARRIVAL | TOTAL (daily-operating).

Each flight row carries its wake category (H/M) from the fleet-based classifier
and an operating flag (daily vs date-restricted/cancelled).

Output path is resolved via paths.py (your base dir / env var / repo root).
Run:  python make_xlsx.py
"""

from collections import defaultdict
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from flight_data import build_flights
from aircraft_types import assign_type
from paths import out

OUT = out("fukuoka_flights_dec2026.xlsx")

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")   # dark blue header
HEADER_FONT = Font(color="FFFFFF", bold=True)


def _style_header(ws, ncols):
    """Bold white-on-blue header row + frozen top row."""
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "A2"


def _autofit(ws):
    """Rough column auto-width based on longest cell text."""
    for col in ws.columns:
        width = max((len(str(c.value)) for c in col if c.value is not None), default=10)
        ws.column_dimensions[get_column_letter(col[0].column)].width = min(width + 2, 40)


def _flight_rows(flights):
    """Return (header, rows) for a flight list, one row per movement."""
    header = ["Flight No", "Movement", "Sector", "Route", "IATA",
              "FUK Time", "Other Time", "Wake Cat", "ICAO Type",
              "Codeshare", "Operates Daily", "Note"]
    rows = []
    for f in sorted(flights, key=lambda x: (x.fuk_time or "99:99", x.flight_no)):
        icao, wake = assign_type(f.flight_no, f.sector, f.iata)
        rows.append([
            f.flight_no,
            "Departure" if f.movement == "DEP" else "Arrival",
            "Domestic" if f.sector == "DOM" else "International",
            f.route, f.iata,
            f.fuk_time, f.other_time,
            wake, icao,
            f.codeshare, "Yes" if f.daily else "No", f.note,
        ])
    return header, rows


def _write_sheet(wb, title, flights):
    ws = wb.create_sheet(title)
    header, rows = _flight_rows(flights)
    ws.append(header)
    for r in rows:
        ws.append(r)
    _style_header(ws, len(header))
    _autofit(ws)
    return ws


def main():
    # include cancelled/date-restricted too, so the workbook is the COMPLETE list
    flights = build_flights(include_cancelled=True, daily_only=False)
    dom = [f for f in flights if f.sector == "DOM"]
    intl = [f for f in flights if f.sector == "INT"]

    wb = Workbook()
    wb.remove(wb.active)                               # drop the default blank sheet

    _write_sheet(wb, "All Flights", flights)
    _write_sheet(wb, "Domestic", dom)
    _write_sheet(wb, "International", intl)

    # Hourly sheet uses only daily-operating, non-cancelled flights
    daily = build_flights(include_cancelled=False, daily_only=True)
    dep = defaultdict(int)
    arr = defaultdict(int)
    for f in daily:
        hh = int(f.fuk_time.split(":")[0])
        (dep if f.movement == "DEP" else arr)[hh] += 1
    ws = wb.create_sheet("Hourly")
    ws.append(["HOUR", "DEPARTURE", "ARRIVAL", "TOTAL"])
    for hh in range(24):
        d, a = dep[hh], arr[hh]
        if d or a:
            ws.append([f"{hh:02d}:00", d, a, d + a])
    ws.append(["TOTAL", sum(dep.values()), sum(arr.values()),
               sum(dep.values()) + sum(arr.values())])
    _style_header(ws, 4)
    _autofit(ws)

    wb.save(OUT)
    print(f"Wrote {OUT}")
    print(f"  All Flights : {len(flights)} movements "
          f"(incl. cancelled/date-restricted)")
    print(f"  Domestic    : {len(dom)}")
    print(f"  International: {len(intl)}")


if __name__ == "__main__":
    main()
