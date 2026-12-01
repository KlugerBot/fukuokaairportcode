"""
Turn the June 2023 timetable into a list of Movement objects for the model.

This bridges flight_data.py (the raw schedule) and runway_model.py (the
capacity sequencer). Each timetable entry becomes one Movement with its wake
category resolved via the fleet-based classifier.
"""

from typing import List
from flight_data import build_flights
from aircraft_types import assign_type
from runway_model import Movement, hhmm_to_sec
import config as C


def build_movements(daily_only: bool = True,
                    include_cancelled: bool = False,
                    medium_uplift: float = 0.0) -> List[Movement]:
    """
    Build Movement objects from the timetable.

    daily_only       : keep only regularly-operating flights (representative day).
    include_cancelled: keep 運休/CXL services (default False).
    medium_uplift    : FUTURE-GROWTH lever. Fraction (0..1) of HEAVY movements to
                       reclassify as MEDIUM, mirroring the Changi +5% medium
                       assumption. 0.0 = present-day June 2023 mix.
    """
    flights = build_flights(include_cancelled=include_cancelled,
                            daily_only=daily_only)
    op_start = hhmm_to_sec(C.OP_START_HHMM)
    op_end = hhmm_to_sec(C.OP_END_HHMM)

    movements = []
    for f in flights:
        _, wake = assign_type(f.flight_no, f.sector, f.iata)   # H or M
        sched = hhmm_to_sec(f.fuk_time)
        # keep only movements inside the operating window 07:00-22:00
        if not (op_start <= sched <= op_end):
            continue
        movements.append(Movement(
            flight_no=f.flight_no,
            kind="ARR" if f.movement == "ARR" else "DEP",
            sector=f.sector,
            wake=wake,
            sched_sec=sched,
        ))

    # FUTURE-GROWTH: optionally shift some Heavies to Medium (LCC growth proxy).
    if medium_uplift > 0.0:
        heavies = [m for m in movements if m.wake == "H"]
        n_shift = int(round(len(heavies) * medium_uplift))
        # shift the LATEST-scheduled heavies first (arbitrary but deterministic)
        for m in sorted(heavies, key=lambda x: x.sched_sec, reverse=True)[:n_shift]:
            m.wake = "M"

    return movements


if __name__ == "__main__":
    mv = build_movements()
    from collections import Counter
    print(f"Movements in operating window: {len(mv)}")
    print("  by kind:", Counter(m.kind for m in mv))
    print("  by wake:", Counter(m.wake for m in mv))
