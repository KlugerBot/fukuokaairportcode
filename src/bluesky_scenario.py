"""
Generate a native BlueSky scenario (.scn) file from the movements.

A .scn file is BlueSky's standard, reproducible input format: each line is
"HH:MM:SS.00>COMMAND ...", executed when the sim clock reaches that time.
Keeping scenarios as .scn (rather than hard-coded Python) matches BlueSky's
own samples and lets you replay/visualise them in the BlueSky GUI on VSCode.

We spawn each FUK movement as a real aircraft:
  - ARRIVAL : created ~15 NM out on final to the assigned runway, descending.
  - DEPARTURE: created at the runway threshold, then told to climb out.

The scenario is for VISUALISATION / grounding in a real ATM sim; the capacity
METRICS come from runway_model.py. Both are driven by the same movements and
the same runway policy, so they stay consistent.
"""

import math
from typing import List
import config as C
from runway_model import Movement, sec_to_hhmm


def _sec_to_scn_time(sec: float) -> str:
    """BlueSky scenario timestamp 'HH:MM:SS.00'."""
    sec = int(sec)
    return f"{(sec//3600)%24:02d}:{(sec%3600)//60:02d}:{sec%60:02d}.00"


def _point_on_final(thr_lat, thr_lon, dist_nm, brg_deg):
    """
    Return a lat/lon `dist_nm` BEFORE the threshold along the approach course.
    An arrival approaches FROM the direction opposite the runway heading, so we
    project backwards from the threshold on the reciprocal bearing.
    """
    recip = (brg_deg + 180.0) % 360.0                 # reciprocal of runway heading
    R_nm = 3440.065                                   # Earth radius in NM
    d = dist_nm / R_nm                                # angular distance
    br = math.radians(recip)
    lat1 = math.radians(thr_lat)
    lon1 = math.radians(thr_lon)
    lat2 = math.asin(math.sin(lat1)*math.cos(d) + math.cos(lat1)*math.sin(d)*math.cos(br))
    lon2 = lon1 + math.atan2(math.sin(br)*math.sin(d)*math.cos(lat1),
                             math.cos(d) - math.sin(lat1)*math.sin(lat2))
    return math.degrees(lat2), math.degrees(lon2)


def generate_scn(movements: List[Movement], out_path: str, title: str):
    """
    Write a .scn file for the given (already runway-assigned) movements.

    Assumes each Movement has .runway and .actual_sec set (i.e. run the model
    first). Uses actual_sec so the BlueSky picture matches the sequenced plan.
    """
    lines = []
    # header comment (BlueSky ignores '#'): records what this scenario is
    lines.append(f"# {title}")
    lines.append("# Auto-generated from June 2023 FUK timetable. Times are JST.")
    # zero the clock and set a 1 s simulation step for smooth sequencing
    lines.append("00:00:00.00>DT 1")                  # 1-second sim timestep
    lines.append(f"00:00:00.00>PAN {C.FUK_LAT} {C.FUK_LON}")   # centre view on FUK

    for mv in sorted(movements, key=lambda m: (m.actual_sec or m.sched_sec)):
        t = _sec_to_scn_time(mv.actual_sec if mv.actual_sec is not None else mv.sched_sec)
        thr_lat, thr_lon = C.THR[mv.runway] if mv.runway in C.THR else C.THR[C.RWY_EAST]
        actype = "B789" if mv.wake == "H" else "B738"   # representative type by wake cat

        if mv.kind == "ARR":
            # place the arrival 15 NM out on final, 5000 ft, 180 kt, inbound
            lat, lon = _point_on_final(thr_lat, thr_lon, 15.0, C.RWY_HEADING)
            # CRE <id> <type> <lat> <lon> <hdg> <alt_ft> <spd_kt>
            lines.append(f"{t}>CRE {mv.flight_no} {actype} {lat:.5f} {lon:.5f} "
                         f"{C.RWY_HEADING:.0f} 5000 180")
            # send it to the runway threshold and command the descent
            lines.append(f"{t}>ADDWPT {mv.flight_no} {thr_lat:.5f} {thr_lon:.5f}")
            lines.append(f"{t}>ALT {mv.flight_no} 0")   # descend toward touchdown
        else:
            # departure: create at the threshold, low speed, then climb out
            lines.append(f"{t}>CRE {mv.flight_no} {actype} {thr_lat:.5f} {thr_lon:.5f} "
                         f"{C.RWY_HEADING:.0f} 0 0")
            lines.append(f"{t}>SPD {mv.flight_no} 250")  # accelerate
            lines.append(f"{t}>ALT {mv.flight_no} 10000") # initial climb

    with open(out_path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return out_path
