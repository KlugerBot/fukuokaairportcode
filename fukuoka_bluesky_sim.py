"""
Fukuoka Airport (RJFF) runway-capacity simulation - SINGLE FILE.

Reads the flight CSV, sequences every movement onto the two parallel runways
under a chosen operating policy (respecting ICAO wake separation + the FAA AIM
dependent-parallel diagonal stagger), reports Changi-style capacity metrics, and
runs the scenario in a headless BlueSky simulation for grounding. Optionally
writes the per-flight result back to CSV.

HOW TO RUN (VSCode):
    You only need TWO files in one folder: this script + fukuoka_flights.csv
        pip install bluesky-simulator==1.1.1          # only needed for --bluesky
        python fukuoka_bluesky_sim.py                 # scenario S1 (current AIP), print metrics
        python fukuoka_bluesky_sim.py --scenario S0_SINGLE_PRE2025   # historical baseline
        python fukuoka_bluesky_sim.py --all           # every scenario, present day
        python fukuoka_bluesky_sim.py --all --all-years             # 2026 + 2030 + 2035
        python fukuoka_bluesky_sim.py --bluesky       # also run headless BlueSky
        python fukuoka_bluesky_sim.py --save          # also write results CSV

Flight data: Fukuoka December 2026 timetable (fukuoka_flights.csv, 480 daily
movements). Weekday-alternating flights carry combined callsigns such as
"MM160/MM162"; these are used as-is in the BlueSky scenario.

DUAL-RUNWAY ARRIVAL SEPARATION (the core physics):
    FUK's two runways are 210.6 m (691 ft) apart. This is FAR below the 4,300 ft
    needed for INDEPENDENT simultaneous parallel approaches (FAA AIM 5-4-15), so
    those are excluded. BUT the AIM 5-4-14(e) explicitly permits DEPENDENT
    parallel approaches to runways spaced "less than 2500 feet apart" when
    specifically authorized, using STAGGERED aircraft with a diagonal separation
    of not less than 1.5 NM, and requiring glideslope descent for wake
    mitigation. We therefore model dual-runway arrivals as a DEPENDENT STAGGERED
    stream: an arrival on one runway must be >= DEP_PARALLEL_DIAGONAL_NM (1.5 NM)
    diagonally behind the most recent arrival on the OTHER runway, converted to
    a time offset via approach speed. Normal ICAO in-trail wake separation still
    applies WITHIN each runway. This replaces the earlier (over-conservative)
    "fully serialized single arrival stream" model.

16R EQUIPMENT CAVEAT:
    Per the AIP (AD2.12/AD2.20), 16R/34L currently has NIL approach lighting
    (no PALS/TDZ/distance markers), so as-equipped it is a DEPARTURES-ONLY
    runway and cannot take routine instrument arrivals. Scenarios that land
    aircraft on 16R (S2, S3A, S3B, S4-overflow, S5) are therefore "16R-EQUIPPED"
    COUNTERFACTUALS: they are regulation-legal under AIM 5-4-14 *if* 16R is
    fitted with an approach-aid system in the future. Their value is precisely
    to quantify the capacity benefit of equipping 16R -- i.e. they strengthen
    the case for that infrastructure upgrade. S0 and S1 need no such caveat.

Scenarios:
    S0_SINGLE_PRE2025              one runway, all traffic (pre-2025 historical baseline)
    S1_CURRENT_AIP                 CURRENT published mode (semi-mixed, 2c-type):
                                   16L mixed/arrival-dominant (all arrivals + east-apron
                                   deps); 16R departures-only (west-apron deps). As-equipped.
    S2_DEPENDENT_STAGGERED         both runways take arrivals as a DEPENDENT STAGGERED
                                   stream (1.5 NM diagonal, AIM 5-4-14(e)); deps by apron
                                   side. The regulation-faithful dual-arrival case.
                                   [16R-equipped counterfactual]
    S3A_MIXED_RELAXEDAPRONRULES    both runways mixed, apron convention RELAXED:
                                   any flight may use either runway (earliest-available).
                                   = operational-improvement ceiling. [16R-equipped]
    S3B_MIXED_CURRENTAPRONRULES    both runways mixed, apron convention ENFORCED:
                                   east-apron (DOM)->16L, west-apron (INT)->16R, arr & dep.
                                   The S3A-vs-S3B delta = the cost of the apron convention.
                                   [16R-equipped counterfactual]
    S4_SEMI_MIXED                  arrivals->16L; 16R = deps + overflow arrivals.
                                   [16R-equipped counterfactual for the overflow arrivals]
    S5_DEDICATED_MEDIUM            16R dedicated to Medium arrivals (cut wake gaps).
                                   [16R-equipped counterfactual]

References: ICAO Doc 4444 Ch.8 Table 8-1 (in-trail wake); FAA AIM 5-4-14
(dependent parallel, 1.5 NM diagonal for <2500 ft spacing), 5-4-15 (independent
needs 4,300 ft -- excluded); AIP RJFF AD2.12 (210.6 m spacing, 16R Nil
lighting), AD2.20 (apron-side runway assignment). See docs/REFERENCES.md.
"""

import os
import csv
import sys
import math
import argparse

# ============================================================================
# 0. BASE DIRECTORY  (where the input CSV lives and outputs are written)
# ============================================================================
BASE_DIR = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)
if not os.path.isdir(BASE_DIR):                       # portable fallback for non-Windows
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Find the flight data CSV. Look in BASE_DIR first, then next to this script
# (so "sim + csv in the same folder" just works anywhere).
_HERE = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV = os.path.join(BASE_DIR, "fukuoka_flights.csv")
if not os.path.isfile(INPUT_CSV):
    INPUT_CSV = os.path.join(_HERE, "fukuoka_flights.csv")   # fallback: beside the script

# BlueSky wants a writable working dir under $HOME; force it inside BASE_DIR so
# it never tries to write to a read-only location (harmless on your own machine).
os.environ["HOME"] = BASE_DIR
os.environ["USERPROFILE"] = BASE_DIR                  # Windows equivalent of HOME

# ============================================================================
# 1. CONSTANTS  (sourced; see docs/REFERENCES.md)
# ============================================================================
RWY_HEADING = 150.24                                  # runway "16" true bearing (deg)
RWY_EAST = "16L"                                      # 2800 m, east, original
RWY_WEST = "16R"                                      # 2500 m, west, new (210.6 m away)
THR = {                                               # threshold coords (AIP AD2.12)
    "16L": (33.59692, 130.44319),
    "16R": (33.59597, 130.44122),
}
OP_START_S = 7 * 3600                                 # 07:00 JST (AIP AD2.20 curfew)
OP_END_S = 22 * 3600                                  # 22:00 JST

# ICAO Doc 4444 Ch.8 Table 8-1: in-trail wake separation DISTANCE (NM).
WAKE_SEP_NM = {("H", "H"): 4.0, ("H", "M"): 5.0, ("H", "L"): 6.0, ("M", "L"): 5.0}
BASE_SEP_NM = 3.0                                     # baseline TMA radar separation
APPROACH_SPEED_KT = {"H": 150, "M": 140, "L": 120}   # final-approach ground speed
ROT_S = 60                                            # runway occupancy time (arr or dep)
DEP_SEP_S = {("H", "H"): 120, ("H", "M"): 120, ("M", "H"): 90, ("M", "M"): 90}
DEP_SEP_DEFAULT_S = 90
BENCHMARK_HR = {"current": 35, "taxiway": 38, "two_runway": 40}   # official FUK figures

# --- Dependent-parallel diagonal stagger (FAA AIM 5-4-14) --------------------
# FUK runways are 210.6 m (691 ft) apart: below 4,300 ft -> INDEPENDENT
# simultaneous parallel approaches are NOT permitted (AIM 5-4-15, excluded).
# BUT AIM 5-4-14(e) permits DEPENDENT STAGGERED parallel approaches at <2500 ft
# spacing when specifically authorized, with diagonal separation of not less
# than 1.5 NM (the sub-2500 ft, wake-mitigation value; the 1.0 NM value in
# 5-4-14(c) is for 2,500-3,600 ft spacing, which does not apply here). We model
# dual-runway arrivals with this diagonal: two landings on opposite runways must
# be >= DEP_PARALLEL_DIAGONAL_NM apart along the approach, NOT simultaneous and
# NOT fully serialized.
DEP_PARALLEL_DIAGONAL_NM = 1.5                        # AIM 5-4-14(e)

# ============================================================================
# 1b. SCENARIO METADATA (which scenarios land aircraft on 16R)
# ============================================================================
# Scenarios that put ARRIVALS on 16R are only realisable if 16R is fitted with
# an approach-aid system in the future (currently Nil, AIP AD2.12). They are
# modelled as "16R-equipped counterfactuals" -- legal under AIM 5-4-14 given the
# equipment -- and quantify the capacity benefit of equipping 16R.
REQUIRES_16R_EQUIPPED = {
    "S2_DEPENDENT_STAGGERED",
    "S3A_MIXED_RELAXEDAPRONRULES",
    "S3B_MIXED_CURRENTAPRONRULES",
    "S4_SEMI_MIXED",            # the overflow-arrivals portion needs 16R equipped
    "S5_DEDICATED_MEDIUM",
}

# --- Future-growth settings (Kyushu Reg. Dev. Bureau R1 forecast; see docs) --
# Official annual movements (万回/yr): 2025=17.7, 2030=17.8, 2035=18.2.
# Present day = December 2026 timetable. Its annual level is not published in
# that forecast, so it is linearly interpolated between 2025 and 2030:
#     2026 = 17.7 + (17.8 - 17.7) * 1/5 = 17.72 万回/yr
# Movement uplift = forecast / 17.72 - 1.
# Medium-share uplift keeps the ratio used in the original study
# (+5% medium per +8% movements, i.e. ~0.63 x the movement uplift), mirroring
# Changi's LCC-led +5% medium assumption.
FORECAST_10K = {"2025": 17.7, "2030": 17.8, "2035": 18.2}         # official
BASELINE_10K = FORECAST_10K["2025"] + (FORECAST_10K["2030"] - FORECAST_10K["2025"]) * 1 / 5
MEDIUM_PER_MOVE = 0.63                                            # 0.05 / 0.08

def _growth(year):
    move = FORECAST_10K[year] / BASELINE_10K - 1.0                # e.g. 2035: +2.7%
    return (move, move * MEDIUM_PER_MOVE)

GROWTH = {
    # year: (extra movement fraction, medium-share uplift fraction)
    "2026": (0.00, 0.00),     # present day (December 2026 schedule as-is)
    "2030": _growth("2030"),  # 17.8/17.72 -> +0.45% movements, +0.28% medium share
    "2035": _growth("2035"),  # 18.2/17.72 -> +2.7% movements,  +1.7% medium share
}

# ============================================================================
# 2. DATA: read the flight CSV into simple dict rows
# ============================================================================
def load_flights(path, year="2026"):
    """
    Read the CSV; return list of dicts with sched_sec added; keep op-window only.

    year : "2026" (present) or a GROWTH key ("2030"/"2035"). Growth applies:
      (1) a Medium-share uplift (reclassify some Heavies as Medium), and
      (2) a movement uplift (clone a fraction of flights to add traffic),
      per the official Kyushu Reg. Dev. Bureau forecast (see docs/REFERENCES.md).
    """
    flights = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            h, m = r["fuk_time"].split(":")
            sched = int(h) * 3600 + int(m) * 60        # seconds since midnight
            if not (OP_START_S <= sched <= OP_END_S):  # inside 07:00-22:00 only
                continue
            r["sched_sec"] = sched
            r["actual_sec"] = None
            r["runway"] = None
            r["delay_s"] = 0.0
            flights.append(r)

    move_up, med_up = GROWTH.get(year, (0.0, 0.0))

    # (1) Medium-share uplift: flip the latest-scheduled Heavies to Medium,
    #     reflecting LCC-led (narrow-body) growth -- the Changi +5% assumption.
    if med_up > 0:
        heavies = [f for f in flights if f["wake"] == "H"]
        n = int(round(len(heavies) * med_up))
        for f in sorted(heavies, key=lambda x: x["sched_sec"], reverse=True)[:n]:
            f["wake"] = "M"

    # (2) Movement uplift: clone a fraction of flights (offset by +30 min, new
    #     callsign) to add the forecast extra traffic while keeping the shape.
    if move_up > 0:
        base = list(flights)
        n = int(round(len(base) * move_up))
        step = max(1, len(base) // n) if n else 1
        added = 0
        for i in range(0, len(base), step):
            if added >= n:
                break
            src = base[i]
            clone = dict(src)
            clone["flight_no"] = src["flight_no"] + "X"            # unique callsign
            clone["sched_sec"] = min(src["sched_sec"] + 1800, OP_END_S)  # +30 min
            flights.append(clone)
            added += 1

    return flights

# ============================================================================
# 3. SEPARATION HELPERS
# ============================================================================
def arrival_gap_s(lead_wake, follow_wake):
    """Min time gap between two successive ARRIVALS on one runway (wake-driven)."""
    dist = WAKE_SEP_NM.get((lead_wake, follow_wake), BASE_SEP_NM)   # NM required
    t = dist / APPROACH_SPEED_KT[follow_wake] * 3600.0             # NM/(NM/h)->s
    return max(t, ROT_S)                                           # runway must clear too

def diagonal_gap_s(follow_wake):
    """Min time offset for the DEPENDENT STAGGERED diagonal across the two
    close-parallel runways (AIM 5-4-14(e), 1.5 NM), converted via approach
    speed. Applied between an arrival and the most recent arrival on the OTHER
    runway. Much less restrictive than full serialization."""
    return DEP_PARALLEL_DIAGONAL_NM / APPROACH_SPEED_KT[follow_wake] * 3600.0

def departure_gap_s(lead_wake, follow_wake):
    """Min time gap between two successive DEPARTURES on one runway."""
    return DEP_SEP_S.get((lead_wake, follow_wake), DEP_SEP_DEFAULT_S)

# ============================================================================
# 4. RUNWAY (tracks when it's next free and who used it last)
# ============================================================================
class Runway:
    def __init__(self, name):
        self.name = name
        self.free_at = 0.0          # earliest time runway is available (s)
        self.last_wake = None       # wake cat of previous mover
        self.last_kind = None       # DEP/ARR of previous mover

    def earliest(self, f):
        """Earliest time this runway can take flight f (gap + free + scheduled)."""
        if self.last_wake is None:
            gap = 0.0                                               # idle so far
        elif f["movement"] == "ARR" and self.last_kind == "ARR":
            gap = arrival_gap_s(self.last_wake, f["wake"])          # wake in-trail
        elif f["movement"] == "DEP" and self.last_kind == "DEP":
            gap = departure_gap_s(self.last_wake, f["wake"])        # dep time sep
        else:
            gap = 0.0                                               # arr<->dep: only ROT (in free_at)
        return max(self.free_at + gap, f["sched_sec"])

    def assign(self, f, t):
        """Commit flight f to this runway at time t."""
        f["runway"] = self.name
        f["actual_sec"] = t
        f["delay_s"] = t - f["sched_sec"]
        self.free_at = t + ROT_S                                   # busy for ROT
        self.last_wake = f["wake"]
        self.last_kind = f["movement"]

# ============================================================================
# 5. RUNWAY-ASSIGNMENT POLICIES  (one per scenario)
# ============================================================================
def pol_single(f, rwys):            return RWY_EAST                # S0: everything east
def pol_current_aip(f, rwys):                                     # S1: current published mode
    # Semi-mixed (2c-type), AS-EQUIPPED: 16L takes ALL arrivals + east-apron
    # (domestic) departures; 16R takes west-apron (international) departures
    # only (16R has Nil approach lighting -> no arrivals). This is how FUK
    # actually operates today per AIP AD2.20 1.3.
    if f["movement"] == "ARR":
        return RWY_EAST
    return RWY_EAST if f["sector"] == "DOM" else RWY_WEST
def pol_dependent_staggered(f, rwys):                            # S2
    # Both runways take arrivals (16R-equipped counterfactual), sequenced as a
    # DEPENDENT STAGGERED stream (the 1.5 NM diagonal is enforced in sequence()).
    # Arrivals go to whichever runway is free earliest; deps by apron side.
    if f["movement"] == "DEP":
        return RWY_EAST if f["sector"] == "DOM" else RWY_WEST
    return None                                                   # arr: earliest-available
def pol_mixed_relaxed(f, rwys):    return None                   # S3A: earliest-available (apron relaxed)
def pol_mixed_apron(f, rwys):                                    # S3B: apron rule enforced
    # AIP AD2.20 1.3: east apron (domestic) -> 16L/34R; west apron (intl) ->
    # 16R/34L, "in principle". Applied to BOTH arrivals and departures.
    return RWY_EAST if f["sector"] == "DOM" else RWY_WEST
def pol_semi_mixed(f, rwys):                                     # S4
    if f["movement"] == "DEP": return RWY_WEST                     #   all deps west
    e = rwys[RWY_EAST].earliest(f); w = rwys[RWY_WEST].earliest(f)
    return RWY_WEST if w + 1 < e else RWY_EAST                     #   arr overflow to west
def pol_dedicated_medium(f, rwys):                              # S5
    if f["movement"] == "ARR":
        return RWY_WEST if f["wake"] == "M" else RWY_EAST          #   mediums west, heavies east
    return RWY_EAST                                                #   deps east

POLICIES = {
    "S0_SINGLE_PRE2025": pol_single,
    "S1_CURRENT_AIP": pol_current_aip,
    "S2_DEPENDENT_STAGGERED": pol_dependent_staggered,
    "S3A_MIXED_RELAXEDAPRONRULES": pol_mixed_relaxed,   # apron convention lifted (ceiling)
    "S3B_MIXED_CURRENTAPRONRULES": pol_mixed_apron,     # apron convention enforced
    "S4_SEMI_MIXED": pol_semi_mixed,
    "S5_DEDICATED_MEDIUM": pol_dedicated_medium,
}

# ============================================================================
# 5b. DEPENDENT-STAGGERED ARRIVAL CONSTRAINT  (AIM 5-4-14(e), 1.5 NM diagonal)
# ============================================================================
# FUK's 210.6 m spacing forbids INDEPENDENT simultaneous parallel arrivals
# (AIM 5-4-15 needs 4,300 ft). It DOES permit DEPENDENT STAGGERED parallel
# arrivals (AIM 5-4-14(e)) with a diagonal separation of >= 1.5 NM when 16R is
# equipped. We track the last arrival on EACH runway; an arrival to one runway
# must be at least the diagonal time-offset behind the most recent arrival on
# the OTHER runway. Normal wake in-trail still applies WITHIN each runway (via
# Runway.earliest). This is far less restrictive than the earlier fully-
# serialized single-stream model.
class DependentArrivalTracker:
    """Tracks last arrival time per runway to enforce the cross-runway diagonal."""
    def __init__(self):
        self.last_arr_at = {}       # runway name -> time of last arrival there

    def earliest(self, f, chosen_rwy):
        """Earliest landing time for arrival f on chosen_rwy given the diagonal
        stagger against the most recent arrival on the OTHER runway."""
        other_times = [t for r, t in self.last_arr_at.items() if r != chosen_rwy]
        if not other_times:
            return f["sched_sec"]
        gap = diagonal_gap_s(f["wake"])
        return max(f["sched_sec"], max(other_times) + gap)

    def commit(self, f, t, chosen_rwy):
        self.last_arr_at[chosen_rwy] = t


# ============================================================================
# 6. SEQUENCER  (first-come-first-served through the chosen policy)
# ============================================================================
def sequence(flights, scenario, enforce_dependent_stagger=True):
    """
    Assign every movement to a runway and a time.

    enforce_dependent_stagger : if True (default), dual-runway arrivals obey the
        AIM 5-4-14(e) 1.5 NM diagonal stagger across the two close-parallel
        runways (dependent parallel operation). Set False to disable the
        cross-runway constraint entirely (idealised independent -- not legal
        at FUK, kept only for sensitivity analysis).
    """
    single = (scenario == "S0_SINGLE_PRE2025")
    rwys = {RWY_EAST: Runway(RWY_EAST)}
    if not single:
        rwys[RWY_WEST] = Runway(RWY_WEST)
    dep_arr = DependentArrivalTracker()                            # cross-runway diagonal
    policy = POLICIES[scenario]

    for f in sorted(flights, key=lambda x: x["sched_sec"]):
        choice = policy(f, rwys)
        if choice is None:                                         # earliest-available
            choice = min(rwys, key=lambda r: rwys[r].earliest(f))
        elif choice not in rwys:                                   # single-rwy fallback
            choice = RWY_EAST
        rwy = rwys[choice]

        # the runway's own slot (wake/ROT behind the last mover on THAT runway)
        t = rwy.earliest(f)

        # dual-runway arrivals also obey the cross-runway diagonal stagger: an
        # arrival must be >= 1.5 NM (in time) behind the last arrival on the
        # OTHER runway. Take the later of the in-trail and diagonal times.
        if f["movement"] == "ARR" and enforce_dependent_stagger and not single:
            t = max(t, dep_arr.earliest(f, choice))

        rwy.assign(f, t)
        if f["movement"] == "ARR":
            dep_arr.commit(f, t, choice)                           # advance that runway's stream
    return rwys

# ============================================================================
# 7. METRICS  (Changi-style: delay, holding, demand vs throughput)
# ============================================================================
def report(flights, rwys, scenario):
    arr = [f for f in flights if f["movement"] == "ARR"]
    dep = [f for f in flights if f["movement"] == "DEP"]
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    demand, served = {}, {}
    for f in flights:
        demand[f["sched_sec"] // 3600] = demand.get(f["sched_sec"] // 3600, 0) + 1
        served[int(f["actual_sec"] // 3600)] = served.get(int(f["actual_sec"] // 3600), 0) + 1
    peak_dem_hr = max(demand, key=demand.get)
    load = {n: sum(1 for f in flights if f["runway"] == n) for n in rwys}

    mins = lambda s: f"{int(s)//60}m{int(s)%60:02d}s"
    print("=" * 60)
    print(f"  SCENARIO: {scenario}")
    if scenario in REQUIRES_16R_EQUIPPED:
        print("  [16R-equipped counterfactual: requires 16R approach aids]")
    print("=" * 60)
    print(f"Total movements   : {len(flights)} (ARR {len(arr)}, DEP {len(dep)})")
    print(f"Runway load       : {load}")
    print(f"Avg departure delay : {mins(avg([f['delay_s'] for f in dep]))}")
    print(f"Avg arrival holding : {mins(avg([f['delay_s'] for f in arr]))}")
    print(f"Max departure delay : {mins(max([f['delay_s'] for f in dep], default=0))}")
    print(f"Max arrival holding : {mins(max([f['delay_s'] for f in arr], default=0))}")
    print(f"Peak DEMAND hour  : {peak_dem_hr:02d}:00 with {demand[peak_dem_hr]} movements")
    print("\nHour | demand | served")
    for hh in sorted(set(demand) | set(served)):
        print(f"  {hh:02d}:00 | {demand.get(hh,0):4d}  | {served.get(hh,0):4d}  {'#'*served.get(hh,0)}")
    print("\nPeak demand vs official benchmarks:")
    for k, v in BENCHMARK_HR.items():
        print(f"  {demand[peak_dem_hr]}/hr vs {k} ({v}/hr): "
              f"{'within' if demand[peak_dem_hr] <= v else 'ABOVE'}")

# ============================================================================
# 8. BLUESKY SCENARIO (.scn) GENERATION + HEADLESS RUN
# ============================================================================
def _scn_time(s):
    s = int(s); return f"{(s//3600)%24:02d}:{(s%3600)//60:02d}:{s%60:02d}.00"

def _point_on_final(lat, lon, dist_nm, brg):
    """A point dist_nm before the threshold along the approach course."""
    recip = math.radians((brg + 180) % 360); d = dist_nm / 3440.065
    la, lo = math.radians(lat), math.radians(lon)
    la2 = math.asin(math.sin(la)*math.cos(d) + math.cos(la)*math.sin(d)*math.cos(recip))
    lo2 = lo + math.atan2(math.sin(recip)*math.sin(d)*math.cos(la),
                          math.cos(d) - math.sin(la)*math.sin(la2))
    return math.degrees(la2), math.degrees(lo2)

# --- BlueSky replay timing (.scn export only; does not affect the delay model) --
ARR_SPAWN_NM = 15.0                                   # arrivals spawn this far out on final
ARR_SPAWN_KT = 180                                    # initial arrival speed at spawn
ARR_LEAD_S = 290                                      # measured in BlueSky 1.1.1: 15 NM spawn -> threshold (B738 & B789)
DEP_CLEAR_S = 300                                     # departures are deleted 5 min after take-off


def write_scn(flights, path):
    """Write a native BlueSky .scn with a CRE and a DEL for every flight.

    Timing (all from the sequenced runway time t = actual_sec):
      ARR: CRE at t - ARR_LEAD_S, 15 NM out on final, so it reaches the
           threshold at its sequenced landing time (BlueSky needs ~290 s for
           the 15 NM); DEL at t, i.e. on touchdown (BlueSky does not land
           aircraft at a lat/lon destination, so it would overfly otherwise).
      DEP: CRE at the threshold at t (take-off); DEL at t + DEP_CLEAR_S,
           once it has climbed out of the airport area.
    Follow-up commands (DEST/SPD/ALT) run 2 s after the CRE so the aircraft
    already exists. DEL removes the aircraft, so BlueSky's traffic count shows
    the aircraft actually airborne/on the runway at any moment.
    """
    lines = ["# Fukuoka runway-capacity scenario (times JST)", "00:00:00.00>DT 1"]
    events = []                                                  # (seconds, order, command)
    for f in flights:
        acid = f["flight_no"]
        t = f["actual_sec"]                                      # sequenced runway time
        tlat, tlon = THR.get(f["runway"], THR[RWY_EAST])
        typ = "B789" if f["wake"] == "H" else "B738"            # type by wake cat
        if f["movement"] == "ARR":
            t0 = max(0, t - ARR_LEAD_S)                          # spawn time on final
            la, lo = _point_on_final(tlat, tlon, ARR_SPAWN_NM, RWY_HEADING)
            events += [(t0, 0, f"CRE {acid} {typ} {la:.5f} {lo:.5f} {RWY_HEADING:.0f} 5000 {ARR_SPAWN_KT}"),
                       (t0 + 2, 1, f"DEST {acid} {tlat:.5f} {tlon:.5f}"),
                       (t, 2, f"DEL {acid}")]                    # touchdown
        else:
            events += [(t, 0, f"CRE {acid} {typ} {tlat:.5f} {tlon:.5f} {RWY_HEADING:.0f} 0 0"),
                       (t + 2, 1, f"SPD {acid} 250"), (t + 2, 1, f"ALT {acid} 10000"),
                       (t + DEP_CLEAR_S, 2, f"DEL {acid}")]      # clear of the airport area
    for sec, _, cmd in sorted(events, key=lambda e: (e[0], e[1])):
        lines.append(f"{_scn_time(sec)}>{cmd}")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return path

_BS_READY = False                                     # BlueSky initialised in this process?

def run_bluesky(scn_path, step_dt=5):
    """Execute the .scn headlessly by injecting timed commands (VSCode/Colab-safe).

    Commands are injected against BlueSky's OWN clock (sim.simt), so the replay
    stays in sync whatever step size is used. DT lines in the .scn (meant for
    the GUI) are skipped here so they cannot change the headless step size.
    """
    import re
    import io
    import contextlib
    import bluesky as bs
    global _BS_READY
    if not _BS_READY:                                          # init BlueSky ONCE per process
        bs.init(mode="sim", detached=True)                      # headless, no GUI
        _BS_READY = True
    from bluesky import stack, sim, traf
    sim.reset()                                                # clock -> 0, no aircraft (needed for --all)
    stack.stack("OP"); stack.stack(f"DT {step_dt}")
    pat = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?>(.*)$")
    cmds = []
    for line in open(scn_path):
        m = pat.match(line.strip())
        if m:
            h, mn, s, c = m.groups()
            if c.split()[0].upper() == "DT":                    # GUI-only setting
                continue
            cmds.append((int(h)*3600 + int(mn)*60 + int(s), c))
    cmds.sort(key=lambda x: x[0])                               # stable: keeps CRE before DEST/DEL
    i = 0; peak = 0; end = cmds[-1][0] + 300
    max_steps = int(end / step_dt) * 2 + 1000                  # safety stop if the clock stalls
    # Swallow BlueSky's internal command-timing warnings so the console stays clean.
    with contextlib.redirect_stderr(io.StringIO()):
        for _ in range(max_steps):
            if sim.simt > end:
                break
            while i < len(cmds) and cmds[i][0] <= sim.simt:
                stack.stack(cmds[i][1]); i += 1
            sim.step(); peak = max(peak, traf.ntraf)
    if sim.simt <= end:
        print(f"[BlueSky] WARNING: sim clock stopped at {_scn_time(sim.simt)} "
              f"(expected {_scn_time(end)}); replay incomplete")
    print(f"[BlueSky] injected {len(cmds)} commands; peak concurrent aircraft {peak}; "
          f"remaining at end {traf.ntraf}")

# ============================================================================
# 9. OPTIONAL: write per-flight results back to CSV
# ============================================================================
def save_results(flights, scenario, year="2026"):
    tag = scenario if year == "2026" else f"{scenario}_{year}"
    path = os.path.join(BASE_DIR, f"results_{tag}.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["flight_no", "movement", "sector", "wake",
                    "runway", "sched", "actual", "delay_s"])
        for f in sorted(flights, key=lambda x: x["actual_sec"]):
            w.writerow([f["flight_no"], f["movement"], f["sector"], f["wake"],
                        f["runway"], _scn_time(f["sched_sec"]),
                        _scn_time(f["actual_sec"]), int(f["delay_s"])])
    print(f"Results written: {path}")

# ============================================================================
# 9b. SUMMARY ACROSS SCENARIOS (the before/after comparison)
# ============================================================================
def write_comparison(all_metrics, year="2026"):
    """Write one comparison CSV: one row per scenario, key metrics side by side."""
    tag = "" if year == "2026" else f"_{year}"
    path = os.path.join(BASE_DIR, f"comparison_all_scenarios{tag}.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["scenario", "year", "total", "arrivals", "departures",
                    "avg_dep_delay_s", "avg_arr_hold_s",
                    "max_dep_delay_s", "max_arr_hold_s",
                    "peak_demand_hour", "peak_demand_count", "runway_load",
                    "requires_16R_equipped"])
        for m in all_metrics:
            w.writerow([m["scenario"], year, m["total"], m["arr"], m["dep"],
                        round(m["avg_dep"]), round(m["avg_arr"]),
                        round(m["max_dep"]), round(m["max_arr"]),
                        f"{m['peak_hr']:02d}:00", m["peak_cnt"], m["load"],
                        "yes" if m["scenario"] in REQUIRES_16R_EQUIPPED else "no"])
    print(f"\nComparison summary written: {path}")


def print_comparison_table(all_metrics, year="2026"):
    """Print a readable side-by-side comparison table to the console (seconds)."""
    print("\n" + "=" * 92)
    print(f"  SIDE-BY-SIDE COMPARISON  (year {year})   delays in SECONDS   * = needs 16R equipped")
    print("=" * 92)
    hdr = (f"{'scenario':<30}{'total':>6}{'avg dep':>9}{'avg arr':>9}"
           f"{'max dep':>9}{'max arr':>9}{'  16R?':>7}")
    print(hdr)
    print("-" * 92)
    for m in all_metrics:
        flag = "*" if m["scenario"] in REQUIRES_16R_EQUIPPED else ""
        print(f"{m['scenario']:<30}{m['total']:>6}"
              f"{round(m['avg_dep']):>9}{round(m['avg_arr']):>9}"
              f"{round(m['max_dep']):>9}{round(m['max_arr']):>9}{flag:>7}")
    print("-" * 92)
    print("Delays are per-movement queueing delay vs schedule, in seconds.")


def collect_metrics(flights, rwys, scenario):
    """Pull the headline numbers for the comparison CSV."""
    arr = [f for f in flights if f["movement"] == "ARR"]
    dep = [f for f in flights if f["movement"] == "DEP"]
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    demand = {}
    for f in flights:
        demand[f["sched_sec"] // 3600] = demand.get(f["sched_sec"] // 3600, 0) + 1
    peak_hr = max(demand, key=demand.get)
    return {
        "scenario": scenario, "total": len(flights), "arr": len(arr), "dep": len(dep),
        "avg_dep": avg([f["delay_s"] for f in dep]),
        "avg_arr": avg([f["delay_s"] for f in arr]),
        "max_dep": max([f["delay_s"] for f in dep], default=0),
        "max_arr": max([f["delay_s"] for f in arr], default=0),
        "peak_hr": peak_hr, "peak_cnt": demand[peak_hr],
        "load": {n: sum(1 for f in flights if f["runway"] == n) for n in rwys},
    }


def run_one(scenario, year="2026", do_bluesky=False, do_save=False):
    """Run a single scenario: sequence, report, write .scn, optional sim/save."""
    flights = load_flights(INPUT_CSV, year=year)               # fresh data each run
    rwys = sequence(flights, scenario)                         # dependent-stagger on
    report(flights, rwys, scenario)
    tag = scenario if year == "2026" else f"{scenario}_{year}"
    scn = os.path.join(BASE_DIR, f"{tag}.scn")
    write_scn(flights, scn)
    print(f"\nBlueSky scenario written: {scn}")
    if do_bluesky:
        run_bluesky(scn)
    if do_save:
        save_results(flights, scenario, year=year)
    return collect_metrics(flights, rwys, scenario)

# ============================================================================
# 10. MAIN
# ============================================================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1_CURRENT_AIP", choices=list(POLICIES))
    ap.add_argument("--year", default="2026", choices=list(GROWTH),
                    help="traffic year: 2026 (present), 2030 or 2035 (growth)")
    ap.add_argument("--all", action="store_true",
                    help="run EVERY scenario, save each + a comparison CSV")
    ap.add_argument("--all-years", action="store_true",
                    help="with --all, also run 2030 and 2035 growth years")
    ap.add_argument("--bluesky", action="store_true", help="also run headless BlueSky")
    ap.add_argument("--save", action="store_true", help="write per-flight results CSV")
    args = ap.parse_args()

    if args.all:
        years = list(GROWTH) if args.all_years else [args.year]
        for yr in years:                                        # 2026 (+2030,2035)
            all_metrics = []
            for sc in POLICIES:                                 # S0..S5 in order
                all_metrics.append(run_one(sc, year=yr,
                                           do_bluesky=args.bluesky, do_save=True))
                print()
            write_comparison(all_metrics, year=yr)
            print_comparison_table(all_metrics, year=yr)        # console table
    else:
        run_one(args.scenario, year=args.year,
                do_bluesky=args.bluesky, do_save=args.save)


if __name__ == "__main__":
    main()
