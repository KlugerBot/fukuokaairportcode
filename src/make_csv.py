"""
Generate ONE combined CSV for the Fukuoka December 2026 schedule.

The file has two sections:

  SECTION 1 - FLIGHT LIST (side-by-side domestic | international)
    Columns (English, mirroring the requested
    "国内線 出発 時間 到着 時間 国際線 出発 時間 到着 時間"), with an added
    wake category (Cat) next to each flight so the aircraft mix is visible:
      Domestic | Departure | Time | Cat | Arrival | Time | Cat |
      International | Departure | Time | Cat | Arrival | Time | Cat
    Each row pairs, by position, one domestic route's movements with one
    international row. "Departure" = flight number departing FUK + its FUK
    departure time; "Arrival" = flight number arriving at FUK + its FUK
    arrival time. Cat = H (Heavy/widebody) or M (Medium/narrowbody).

  SECTION 2 - HOURLY MOVEMENTS
      HOUR | DEPARTURE | ARRIVAL | TOTAL

Only daily-operating, non-cancelled flights are counted for the hourly
summary (representative operating day). The flight list shows all scheduled
services.
"""

import csv
from collections import defaultdict
from flight_data import build_flights
from aircraft_types import assign_type  # fleet-based wake-category classifier
from paths import out                   # base-dir-aware output path

OUT = out("fukuoka_schedule_dec2026.csv")


def flight_list_rows():
    """Build side-by-side domestic/international positional rows."""
    flights = build_flights(include_cancelled=False, daily_only=False)

    def cat(f):
        # look up wake category for a flight (H or M)
        return assign_type(f.flight_no, f.sector, f.iata)[1]

    def pack(sector):
        # one logical row per movement: (route, dep_no, dep_time, dep_cat, arr_no, arr_time, arr_cat)
        # We list departures and arrivals in schedule order per sector.
        deps = [f for f in flights if f.sector == sector and f.movement == "DEP"]
        arrs = [f for f in flights if f.sector == sector and f.movement == "ARR"]
        deps.sort(key=lambda f: f.fuk_time)
        arrs.sort(key=lambda f: f.fuk_time)
        rows = []
        n = max(len(deps), len(arrs))
        for i in range(n):
            d = deps[i] if i < len(deps) else None
            a = arrs[i] if i < len(arrs) else None
            rows.append((
                (d.route if d else (a.route if a else "")),
                d.flight_no if d else "", d.fuk_time if d else "", cat(d) if d else "",
                a.flight_no if a else "", a.fuk_time if a else "", cat(a) if a else "",
            ))
        return rows

    dom_rows = pack("DOM")
    int_rows = pack("INT")
    n = max(len(dom_rows), len(int_rows))
    out = []
    blank = ("", "", "", "", "", "", "")
    for i in range(n):
        dr = dom_rows[i] if i < len(dom_rows) else blank
        ir = int_rows[i] if i < len(int_rows) else blank
        out.append(list(dr) + list(ir))
    return out


def hourly_rows():
    flights = build_flights(include_cancelled=False, daily_only=True)
    dep = defaultdict(int)
    arr = defaultdict(int)
    for f in flights:
        hh = int(f.fuk_time.split(":")[0])
        if f.movement == "DEP":
            dep[hh] += 1
        else:
            arr[hh] += 1
    rows = []
    for hh in range(24):
        d, a = dep[hh], arr[hh]
        if d or a:
            rows.append((f"{hh:02d}:00", d, a, d + a))
    tot_d = sum(dep.values())
    tot_a = sum(arr.values())
    rows.append(("TOTAL", tot_d, tot_a, tot_d + tot_a))
    return rows


def main():
    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)

        w.writerow(["# SECTION 1: FLIGHT LIST (December 2026, non-cancelled). Cat: H=Heavy/widebody, M=Medium/narrowbody"])
        w.writerow([
            "Domestic", "Departure", "Time", "Cat", "Arrival", "Time", "Cat",
            "International", "Departure", "Time", "Cat", "Arrival", "Time", "Cat",
        ])
        for row in flight_list_rows():
            w.writerow(row)

        w.writerow([])
        w.writerow(["# SECTION 2: HOURLY MOVEMENTS (daily-operating flights)"])
        w.writerow(["HOUR", "DEPARTURE", "ARRIVAL", "TOTAL"])
        for row in hourly_rows():
            w.writerow(row)

    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
