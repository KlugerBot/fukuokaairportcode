"""
Fukuoka Airport (RJFF) runway-capacity simulation - SINGLE FILE.

Reads the flight CSV, sequences every movement onto the two close-parallel
runways (16L/16R, 210.6 m apart) under a chosen operating policy, reports
Changi-style capacity metrics, and writes a native BlueSky .scn scenario
(optionally replayed headless in BlueSky).

HOW TO RUN (VSCode):
    You only need TWO files in one folder: this script + fukuoka_flights.csv
        pip install bluesky-simulator==1.1.1          # only needed for --bluesky
        python fukuoka_bluesky_sim.py                 # S1 (current AIP), present demand
        python fukuoka_bluesky_sim.py --scenario S0_SINGLE_PRE2025
        python fukuoka_bluesky_sim.py --all           # every scenario, present demand
        python fukuoka_bluesky_sim.py --all --all-cases           # + FY2035 Mid/High
        python fukuoka_bluesky_sim.py --saturation    # max hourly throughput per scenario
        python fukuoka_bluesky_sim.py --bluesky       # also run headless BlueSky
        python fukuoka_bluesky_sim.py --save          # also write results CSV

WHAT THE MODEL DOES (Tier 1)
  1. Runway time vs runway occupancy are tracked SEPARATELY. Each movement has
     one runway time (threshold crossing for arrivals, start of take-off roll
     for departures). Pair separations are measured threshold-to-threshold and
     the leader's runway occupancy time (ROT) is a constraint INSIDE that gap
     (gap = max(separation, ROT)), never added on top of it. (The previous
     version added 60 s of ROT on top of every wake gap.)
  2. Closely spaced parallel runway (CSPR) coupling. 210.6 m is below 760 m /
     2,500 ft, so the runways are DEPENDENT for every pair type, not only
     arrival-arrival:
        ARR-ARR  1.5 NM diagonal stagger (FAA JO 7110.308D) AND, behind a wake
                 generator (Heavy), the full in-trail wake minimum, because
                 CSPR are treated as one runway for wake (FAA JO 7110.65
                 3-9-6; ICAO Doc 4444 8.7.3, parallel runways < 760 m).
        DEP-DEP  wake minimum behind a Heavy (single-runway rule), otherwise a
                 60 s reference interval (ICAO WTG guidance uses 60 s where no
                 minimum is defined).
        ARR-DEP  a departure on the other runway may roll once the arrival has
                 touched down; behind a landing Heavy the departure wake time
                 applies (lateral wake drift across 210 m).
        DEP-ARR  the arrival on the other runway must still be >= 2 NM out
                 when the departure starts its roll (no simultaneous landing
                 and take-off at FUK; see MLIT/Fukuoka committee material).
  3. Active-runway crossings. The domestic apron is EAST of 16L and the
     international apron is WEST of 16R. A domestic flight using 16R, or an
     international flight using 16L, must cross the other runway. Each
     crossing blocks the crossed runway for XING_BLOCK_S and adds
     TAXI_PENALTY_S of extra taxi time to that flight.
  4. Aircraft types come from the icao_type column (inferred from published
     fleet data; see src/aircraft_types.py). Wake class, approach speed and
     ROT class are looked up per type (EUROCONTROL Aircraft Performance DB).
  5. Arrival priority. Arrivals are sequenced first (they cannot hold on the
     ground); departures are then inserted into the gaps the arrival stream
     and the runway crossings leave, never moving an arrival.
  6. Demand cases (Fukuoka Airport Function Improvement Committee, 2025-26):
        PRESENT      December 2026 timetable as-is (480 movements/day,
                     ~175,200/yr; current slot limit 40/hr)
        FY2035_MID   223,000 movements/yr (secretariat mid case)
        FY2035_HIGH  240,000 movements/yr (secretariat high case; summer 2025
                     slot requests exceeded 60/hr in some hours)
     Extra flights are added by STRATIFIED SAMPLING (stratum = hour x
     movement x sector), so the fleet mix and daily shape are preserved
     without any hand-picked fleet flips.
  7. Empirical arrival ROT by RECAT-EU group (log-normal; Perez Maroto et
     al. 2026, ADS-B, Barcelona 24R). Departure occupancy is derived from
     EUROCONTROL APD take-off distance and V2. Deterministic runs use the
     distribution means; ROT_FACTOR scales them for sensitivity tests
     (Sekine et al. 2021 used +25% / +50%).

16R EQUIPMENT CAVEAT:
    Per the AIP (AD2.12/AD2.20), 16R/34L has NIL approach lighting, so today
    it is a departures-only runway. Scenarios that land aircraft on 16R (S2,
    S3A, S3B, S4-overflow, S5) are "16R-equipped" counterfactuals. Their value
    is to quantify the capacity benefit of equipping 16R. S0 and S1 need no
    such caveat.

Scenarios:
    S0_SINGLE_PRE2025              one runway, all traffic (pre-2025 baseline)
    S1_CURRENT_AIP                 current published mode: 16L all arrivals +
                                   domestic deps; 16R international deps.
                                   International arrivals cross 16R to the
                                   west apron (as today).
    S2_DEPENDENT_STAGGERED         both runways take arrivals (dependent
                                   staggered); deps by apron side.   [16R-eq]
    S3A_MIXED_RELAXEDAPRONRULES    both runways mixed, any flight may use either
                                   runway (earliest available); cross-apron
                                   use pays runway crossings.        [16R-eq]
    S3B_MIXED_CURRENTAPRONRULES    both runways mixed, apron rule enforced
                                   (DOM->16L, INT->16R): no crossings. [16R-eq]
    S4_SEMI_MIXED                  arrivals 16L (+overflow to 16R); all deps 16R
                                   (domestic deps cross 16L).        [16R-eq]
    S5_DEDICATED_MEDIUM            Medium arrivals 16R, Heavy arrivals 16L;
                                   all deps 16L.                     [16R-eq]

References: see docs/REFERENCES.md (sections are cited inline below).
"""

import os
import csv
import sys
import math
import random
import argparse
import bisect

# ============================================================================
# 0. BASE DIRECTORY  (where the input CSV lives and outputs are written)
# ============================================================================
BASE_DIR = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)
if not os.path.isdir(BASE_DIR):                       # portable fallback for non-Windows
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Find the flight data CSV. Look in BASE_DIR first, then next to this script.
_HERE = os.path.dirname(os.path.abspath(__file__))
INPUT_CSV = os.path.join(BASE_DIR, "fukuoka_flights.csv")
if not os.path.isfile(INPUT_CSV):
    INPUT_CSV = os.path.join(_HERE, "fukuoka_flights.csv")   # fallback: beside the script

# BlueSky wants a writable working dir under $HOME; force it inside BASE_DIR.
os.environ["HOME"] = BASE_DIR
os.environ["USERPROFILE"] = BASE_DIR                  # Windows equivalent of HOME

# ============================================================================
# 1. AIRPORT GEOMETRY AND OPERATING WINDOW  (AIP RJFF AD2.12 / AD2.20)
# ============================================================================
RWY_HEADING = 150.24                                  # runway "16" true bearing (deg)
RWY_EAST = "16L"                                      # 2800 m, east, original runway
RWY_WEST = "16R"                                      # 2500 m, west, new (210.6 m away)
THR = {                                               # threshold coords (AIP AD2.12)
    "16L": (33.59692, 130.44319),
    "16R": (33.59597, 130.44122),
}
APRON_RUNWAY = {"DOM": RWY_EAST, "INT": RWY_WEST}     # apron side -> runway with no crossing
OTHER = {RWY_EAST: RWY_WEST, RWY_WEST: RWY_EAST}      # the parallel runway
OP_START_S = 7 * 3600                                 # 07:00 JST (AIP AD2.20)
OP_END_S = 22 * 3600                                  # 22:00 JST curfew start

# ============================================================================
# 2. AIRCRAFT TYPES  (EUROCONTROL Aircraft Performance Database, checked 2026-12)
# ============================================================================
# legacy  : ICAO Doc 4444 legacy wake category (H/M/L)
# wtg     : ICAO 7-group wake turbulence group (PANS-ATM, Nov 2020) = JCAB eWTS.
#           Groups by MTOM and wing span: B = >=136 t, span 53.34-74.68 m;
#           C = >=136 t, span 38.1-53.34 m; D = 18.6-136 t, span > 32 m;
#           E = 18.6-136 t, span 27.43-32 m; F = 18.6-136 t, span <= 27.43 m;
#           G = <= 18.6 t.
# recat_eu: RECAT-EU group as listed in the APD (used only to look up the
#           empirical ROT distribution, which is published by RECAT-EU group)
# vat_kt  : landing Vat (IAS), used as final-approach ground speed (no wind;
#           FUK elevation 9 m)
# v2_kt, tod_m : take-off V2 (IAS) and take-off distance at MTOW (APD)
TYPE_INFO = {
    #        legacy  wtg  recat_eu  mtow_kg  span_m  vat_kt  v2_kt  tod_m
    "B738": ("M",   "D", "D",     70530,  34.30,  147,    145,   2300),
    "A320": ("M",   "D", "D",     73900,  34.10,  137,    145,   2190),
    "B789": ("H",   "B", "B",    254011,  60.12,  150,    165,   2800),
    "A333": ("H",   "B", "B",    230000,  60.30,  140,    145,   2300),
    "B763": ("H",   "C", "C",    186880,  47.60,  140,    160,   2900),
    "E170": ("M",   "F", "E",     35995,  26.00,  130,    138,   1644),
    "CRJ7": ("M",   "F", "E",     33000,  23.24,  135,    135,   1600),
    "AT45": ("M",   "G", "E",     18600,  24.60,  110,    110,   1000),
    # AT46 (ATR 42-600) has no APD page; same airframe/MTOM as AT45, so AT45 data used.
    "AT46": ("M",   "G", "E",     18600,  24.60,  110,    110,   1000),
}
FALLBACK_TYPE = {"H": "B789", "M": "B738"}            # if a CSV row has no icao_type
KT_TO_MS = 0.514444                                   # knots -> m/s

# ============================================================================
# 3. SEPARATION MINIMA
# ============================================================================
# ICAO Doc 4444 legacy wake separation on approach, distance (NM), Table 8-1.
LEGACY_ARR_NM = {("H", "H"): 4.0, ("H", "M"): 5.0, ("H", "L"): 6.0, ("M", "L"): 5.0}
# ICAO Doc 4444 legacy departure wake minima (s): 2 min behind a Heavy (and
# Light behind Medium). Pairs without a wake minimum use DEP_BASE_S.
LEGACY_DEP_S = {("H", "M"): 120, ("H", "L"): 120, ("M", "L"): 120}
MRS_NM = 3.0                                          # minimum radar separation on final
DEP_BASE_S = 90                                       # same-runway dep-dep, no wake minimum
                                                      #   (radar/SID separation; model assumption
                                                      #   kept from the previous FUK model)
CROSS_DEP_BASE_S = 60                                 # CSPR dep-dep, no wake minimum (ICAO WTG
                                                      #   guidance: 60 s reference when undefined)
ARR_BUFFER_S = 18.0                                   # controller spacing buffer on final =
                                                      #   IAT sigma "no metering" (Sekine et al.
                                                      #   2021, Table 3, after FAA)
DIAGONAL_NM = 1.5                                     # dependent staggered diagonal, CSPR
                                                      #   < 2,500 ft (FAA JO 7110.308D / AIM 5-4-14)
ARR_AFTER_DEP_NM = 2.0                                # next arrival must be >= 2 NM out when a
                                                      #   departure starts its roll (model
                                                      #   assumption, common mixed-mode practice)
CSPR_MIXED_RULE = "strict"                            # ARR<->DEP pairs on the two runways:
                                                      #   "strict"  = as on one runway (FUK cannot
                                                      #   take off and land simultaneously: MLIT /
                                                      #   Fukuoka committee, 2025-26). Default.
                                                      #   "relaxed" = departure may roll
                                                      #   CROSS_ARR_DEP_S after the arrival crossed
                                                      #   the threshold (sensitivity only).
CROSS_ARR_DEP_S = 10.0                                # relaxed rule: touch-down allowance (s)
WAKE_GENERATORS_LEGACY = {"H", "J"}                   # classes whose wake is applied across CSPR

# --- Runway crossings (Tier 1 item 3) -----------------------------------------
XING_BLOCK_S = 40.0                                   # crossed runway blocked while an aircraft
                                                      #   crosses (enter, cross 60 m, clear; assumption)
TAXI_TO_XING_S = 30.0                                 # arrival: runway exit -> hold short of the
                                                      #   other runway (210 m apart; assumption)
TAXI_AFTER_XING_S = 30.0                              # departure: crossing -> line-up point
TAXI_PENALTY_S = 60.0                                 # extra taxi time for a cross-apron routing

# ============================================================================
# 4. RUNWAY OCCUPANCY TIME (ROT)  (Tier 1 item 6, "Gap 2")
# ============================================================================
# Arrival ROT, threshold -> tail clear of the runway, by RECAT-EU group:
# (mean s, standard deviation s), log-normal fit (best AIC/BIC).
# Source: Perez Maroto et al. (2026), Aerospace 13(1) 56, ADS-B, BCN 24R.
ROT_ARR_BY_RECAT_EU = {
    "B": (52.5, 7.0),
    "C": (55.5, 4.8),
    "D": (44.9, 6.6),
    "E": (44.6, 6.6),
    "F": (45.5, 6.8),
}
# Departure occupancy (start of roll -> airborne past the runway): derived from
# the APD take-off distance (MTOW) and V2 with constant acceleration,
# t = 2 * TOD / V2. Upper-bound estimate; coefficient of variation assumed 10%.
DEP_ROT_CV = 0.10
ROT_FACTOR = 1.0                                      # scales ALL ROT means (sensitivity:
                                                      #   1.25 / 1.50 as in Sekine et al. 2021)


def lognormal_params(mean, sd):
    """Convert a (mean, sd) pair to the (mu, sigma) of a log-normal."""
    s2 = math.log(1.0 + (sd / mean) ** 2)             # sigma^2 of ln(X)
    return math.log(mean) - s2 / 2.0, math.sqrt(s2)    # (mu, sigma)


def arr_rot_mean_sd(icao):
    """Mean and sd of arrival ROT (s) for an aircraft type."""
    m, s = ROT_ARR_BY_RECAT_EU[TYPE_INFO[icao][2]]
    return m * ROT_FACTOR, s * ROT_FACTOR


def dep_rot_mean_sd(icao):
    """Mean and sd of departure runway occupancy (s) for an aircraft type."""
    v2 = TYPE_INFO[icao][6] * KT_TO_MS                # m/s
    tod = TYPE_INFO[icao][7]                          # m
    m = 2.0 * tod / v2 * ROT_FACTOR                   # constant-acceleration roll time
    return m, m * DEP_ROT_CV

# ============================================================================
# 5. DEMAND CASES  (Tier 1 item 5, "Gap 1")
# ============================================================================
# Fukuoka Airport Function Improvement Committee (福岡空港機能向上等検討委員会),
# 1st meeting 11 Nov 2025, material reproduced for Fukuoka City Council (28 Jan
# 2026): FY2035 movements, secretariat forecast = 22.3万回 (mid) / 24.0万回 (high).
# Present = December 2026 timetable (480/day) x 365 = 175,200/yr.
DAYS_PER_YEAR = 365
ANNUAL_TARGET = {"PRESENT": None, "FY2035_MID": 223000, "FY2035_HIGH": 240000}
CASES = list(ANNUAL_TARGET)
BENCHMARK_HR = {"pre2019_single": 35, "dual_taxiway_2019": 38,
                "current_slot_limit": 40, "mlit_target": 45}   # official FUK slot values
DEMAND_SEED = 2026                                    # fixed seed: reproducible added flights

# ============================================================================
# 6. SCENARIO METADATA
# ============================================================================
REQUIRES_16R_EQUIPPED = {
    "S2_DEPENDENT_STAGGERED",
    "S3A_MIXED_RELAXEDAPRONRULES",
    "S3B_MIXED_CURRENTAPRONRULES",
    "S4_SEMI_MIXED",            # the overflow-arrivals portion needs 16R equipped
    "S5_DEDICATED_MEDIUM",
}

# ============================================================================
# 7. DATA: read the flight CSV, build each demand case
# ============================================================================
def _hhmm_to_s(txt):
    h, m = txt.split(":")[:2]
    return int(h) * 3600 + int(m) * 60


def enrich(f):
    """Attach the per-type attributes the separation model needs."""
    icao = f.get("icao_type") or FALLBACK_TYPE[f["wake"]]
    if icao not in TYPE_INFO:                          # unknown type -> wake-class fallback
        icao = FALLBACK_TYPE[f["wake"]]
    legacy, wtg, recat_eu, _, _, vat, _, _ = TYPE_INFO[icao]
    f["icao_type"] = icao
    f["wake"] = legacy                                 # legacy class drives the legacy matrix
    f["wtg"] = wtg
    f["recat_eu"] = recat_eu
    f["vat_kt"] = vat
    if f["movement"] == "ARR":
        f["rot_mean"], f["rot_sd"] = arr_rot_mean_sd(icao)
    else:
        f["rot_mean"], f["rot_sd"] = dep_rot_mean_sd(icao)
    f["rot"] = f["rot_mean"]                           # deterministic run uses the mean
    return f


def read_csv(path):
    """Read the flight CSV; keep the 07:00-22:00 operating window."""
    flights = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            sched = _hhmm_to_s(r["fuk_time"])          # seconds since midnight
            if not (OP_START_S <= sched <= OP_END_S):
                continue
            r["sched_sec"] = sched
            flights.append(r)
    return flights


def build_demand(base, case, seed=DEMAND_SEED):
    """
    Return the flight list for a demand case.

    PRESENT: the timetable as-is. FY2035 cases: add
        n_extra = round(N * (annual_target / (N * 365) - 1))
    flights by STRATIFIED SAMPLING. Strata are (hour, movement, sector); each
    stratum receives a share of n_extra proportional to its size (largest
    remainder), and its clones copy a random member's type/sector/route with a
    random minute inside the same hour. This keeps the daily shape and the
    fleet mix of every hour.
    """
    flights = [dict(f) for f in base]
    target = ANNUAL_TARGET[case]
    if target is None:
        return [enrich(f) for f in flights]
    rng = random.Random(seed)
    n = len(flights)
    n_extra = int(round(target / DAYS_PER_YEAR - n))
    strata = {}
    for f in flights:
        key = (f["sched_sec"] // 3600, f["movement"], f["sector"])
        strata.setdefault(key, []).append(f)
    keys = sorted(strata)
    quotas = {k: n_extra * len(strata[k]) / n for k in keys}
    alloc = {k: int(quotas[k]) for k in keys}
    rest = n_extra - sum(alloc.values())
    for k in sorted(keys, key=lambda k: quotas[k] - alloc[k], reverse=True)[:rest]:
        alloc[k] += 1                                   # largest remainder
    added = []
    for k in keys:
        for i in range(alloc[k]):
            src = rng.choice(strata[k])
            clone = dict(src)
            clone["flight_no"] = f"{src['flight_no']}G{i + 1}"     # unique callsign
            hour = k[0]
            if hour * 3600 >= OP_END_S:                 # 22:00 stratum stays at 22:00
                clone["sched_sec"] = OP_END_S
            else:
                clone["sched_sec"] = hour * 3600 + rng.randrange(0, 60) * 60
            added.append(clone)
    return [enrich(f) for f in flights + added]


def load_flights(path=None, case="PRESENT"):
    """Read the CSV and build a demand case (fresh copies each call)."""
    return build_demand(read_csv(path or INPUT_CSV), case)

# ============================================================================
# 8. SEPARATION ENGINE
# ============================================================================
# An "event" is a dict with keys: kind ("ARR", "DEP" or "XING"), t (runway time,
# s), rwy, f (the flight). For XING, rwy = the runway being crossed.
def _arr_sep_nm(lead, follow):
    """Distance minimum between two arrivals (legacy ICAO + MRS)."""
    return max(MRS_NM, LEGACY_ARR_NM.get((lead["wake"], follow["wake"]), 0.0))


def _dep_wake_s(lead, follow):
    """Departure wake minimum (s), 0 if the pair has none."""
    return LEGACY_DEP_S.get((lead["wake"], follow["wake"]), 0.0)


def _is_wake_generator(f):
    return f["wake"] in WAKE_GENERATORS_LEGACY


def _nm_to_s(nm, f):
    """Time for flight f to fly nm at its approach speed."""
    return nm / f["vat_kt"] * 3600.0


def gap_s(lead, follow, same_rwy):
    """
    Minimum time (s) by which `follow` must come after `lead`.
    Runway time = threshold crossing (ARR), start of roll (DEP), start of the
    crossing (XING). ROT is a constraint INSIDE the gap, never added to it.
    """
    lk, fk = lead["kind"], follow["kind"]
    lf, ff = lead["f"], follow["f"]
    if same_rwy:
        if lk == "ARR" and fk == "ARR":
            sep = _nm_to_s(_arr_sep_nm(lf, ff), ff) + ARR_BUFFER_S
            return max(sep, lf["rot_mean"])            # planned with the expected ROT
        if lk == "ARR" and fk in ("DEP", "XING"):
            return lf["rot"]                           # runway vacated
        if lk == "DEP" and fk == "ARR":
            return max(lf["rot"], _nm_to_s(ARR_AFTER_DEP_NM, ff))
        if lk == "DEP" and fk == "DEP":
            return max(DEP_BASE_S, _dep_wake_s(lf, ff))
        if lk == "DEP" and fk == "XING":
            return lf["rot"]                           # departure past the crossing point
        if lk == "XING" and fk in ("ARR", "DEP"):
            return XING_BLOCK_S                        # crossing aircraft clear
        return 0.0                                     # XING-XING: may cross together
    # ---- different (close-parallel) runways ----
    if lk == "XING" or fk == "XING":
        return 0.0                                     # a crossing only blocks its own runway
    if lk == "ARR" and fk == "ARR":
        sep = _nm_to_s(DIAGONAL_NM, ff) + ARR_BUFFER_S
        if _is_wake_generator(lf):                     # CSPR = one runway for wake
            sep = max(sep, _nm_to_s(_arr_sep_nm(lf, ff), ff) + ARR_BUFFER_S)
        return sep
    if lk == "ARR" and fk == "DEP":
        # strict: wait until the arrival has vacated, as on one runway;
        # relaxed: roll shortly after the arrival has touched down
        t = lf["rot"] if CSPR_MIXED_RULE == "strict" else CROSS_ARR_DEP_S
        if _is_wake_generator(lf):
            t = max(t, _dep_wake_s(lf, ff))            # wake drift from the landing Heavy
        return t
    if lk == "DEP" and fk == "ARR":
        t = _nm_to_s(ARR_AFTER_DEP_NM, ff)             # arrival >= 2 NM out at start of roll
        if CSPR_MIXED_RULE == "strict":
            t = max(t, lf["rot"])                      # and departure airborne first
        return t
    # DEP-DEP on CSPR
    return max(CROSS_DEP_BASE_S, _dep_wake_s(lf, ff))


MAX_GAP_S = 600.0                                      # search window (> largest possible gap)


class RunwaySystem:
    """Committed events per runway, kept sorted by runway time."""

    def __init__(self, names):
        self.names = list(names)
        self.times = {n: [] for n in self.names}       # sorted runway times
        self.evs = {n: [] for n in self.names}         # events, same order

    def earliest(self, kind, f, rwy, t0):
        """Earliest t >= t0 at which event (kind, f) fits on rwy between the
        already committed events of BOTH runways (insertion; nothing moves)."""
        e = {"kind": kind, "f": f, "rwy": rwy}
        t = t0
        while True:
            moved = False
            for rw in self.names:
                same = (rw == rwy)
                ts = self.times[rw]
                lo = bisect.bisect_left(ts, t - MAX_GAP_S)
                hi = bisect.bisect_right(ts, t + MAX_GAP_S)
                for c in self.evs[rw][lo:hi]:
                    if c["t"] <= t:                    # c before e
                        need = c["t"] + gap_s(c, e, same)
                        if t < need - 1e-9:
                            t = need; moved = True; break
                    elif c["t"] - t < gap_s(e, c, same) - 1e-9:   # e too close before c
                        t = c["t"] + gap_s(c, e, same); moved = True; break
                if moved:
                    break
            if not moved:
                return t

    def commit(self, kind, f, rwy, t):
        e = {"kind": kind, "f": f, "rwy": rwy, "t": t}
        i = bisect.bisect_right(self.times[rwy], t)
        self.times[rwy].insert(i, t)
        self.evs[rwy].insert(i, e)
        return e

# ============================================================================
# 9. RUNWAY-ASSIGNMENT POLICIES  (one per scenario)
# ============================================================================
# A policy gets the flight and a probe(rwy) -> earliest feasible time, and
# returns a runway name, or None for "earliest available of both".
def pol_single(f, probe):            return RWY_EAST
def pol_current_aip(f, probe):
    # 16L: all arrivals + domestic deps; 16R: international deps (AIP AD2.20 1.3)
    if f["movement"] == "ARR":
        return RWY_EAST
    return APRON_RUNWAY[f["sector"]]
def pol_dependent_staggered(f, probe):
    if f["movement"] == "DEP":
        return APRON_RUNWAY[f["sector"]]
    return None                                        # arrivals: earliest available
def pol_mixed_relaxed(f, probe):     return None       # S3A: earliest available, any flight
def pol_mixed_apron(f, probe):       return APRON_RUNWAY[f["sector"]]   # S3B
def pol_semi_mixed(f, probe):                         # S4
    if f["movement"] == "DEP":
        return RWY_WEST                                # all deps west
    e, w = probe(RWY_EAST), probe(RWY_WEST)
    return RWY_WEST if w + 1 < e else RWY_EAST         # arrival overflow to west
def pol_dedicated_medium(f, probe):                   # S5
    if f["movement"] == "ARR":
        return RWY_WEST if f["wake"] == "M" else RWY_EAST
    return RWY_EAST

POLICIES = {
    "S0_SINGLE_PRE2025": pol_single,
    "S1_CURRENT_AIP": pol_current_aip,
    "S2_DEPENDENT_STAGGERED": pol_dependent_staggered,
    "S3A_MIXED_RELAXEDAPRONRULES": pol_mixed_relaxed,
    "S3B_MIXED_CURRENTAPRONRULES": pol_mixed_apron,
    "S4_SEMI_MIXED": pol_semi_mixed,
    "S5_DEDICATED_MEDIUM": pol_dedicated_medium,
}

# ============================================================================
# 10. SEQUENCER  (arrival priority, then departures into the gaps)
# ============================================================================
def crosses(f, rwy, single):
    """Runway f must cross to reach its apron from rwy (None if none)."""
    if single:
        return None                                    # no apron geometry for pre-2025 S0
    home = APRON_RUNWAY[f["sector"]]
    return None if rwy == home else home               # the runway between rwy and the apron


def _reset(f):
    f.update(runway=None, actual_sec=None, delay_s=0.0, xing_rwy=None,
             xing_sec=None, xing_wait_s=0.0, ground_extra_s=0.0)


def sequence(flights, scenario):
    """
    Assign every movement a runway and a runway time.

    Phase A  arrivals in order of scheduled time, each at the earliest time
             that respects every committed arrival on both runways.
    Phase B  each arrival that landed on the "wrong" side crosses the other
             runway at the first gap after it vacates (taxi-in delay).
    Phase C  departures in order of scheduled time; a cross-apron departure
             first crosses the other runway, then lines up. Departures never
             move an arrival or a crossing.
    """
    single = (scenario == "S0_SINGLE_PRE2025")
    names = [RWY_EAST] if single else [RWY_EAST, RWY_WEST]
    rs = RunwaySystem(names)
    policy = POLICIES[scenario]
    for f in flights:
        _reset(f)

    def choose(f, kind, ready_fn):
        """Pick the runway: policy choice, or earliest of both (tie -> apron side)."""
        cache = {}
        def probe(r):
            if r not in cache:
                cache[r] = ready_fn(r)
            return cache[r][0]
        choice = policy(f, probe)
        if single or choice not in names and choice is not None:
            choice = RWY_EAST
        if choice is None:
            home = APRON_RUNWAY[f["sector"]]
            choice = min(names, key=lambda r: (probe(r), r != home))
        probe(choice)
        return choice, cache[choice]

    # ---- Phase A: arrivals -------------------------------------------------
    arrivals = sorted((f for f in flights if f["movement"] == "ARR"),
                      key=lambda f: (f["sched_sec"], f["flight_no"]))
    for f in arrivals:
        rwy, (t, _) = choose(f, "ARR",
                             lambda r, f=f: (rs.earliest("ARR", f, r, f["sched_sec"]), None))
        rs.commit("ARR", f, rwy, t)
        f["runway"], f["actual_sec"], f["delay_s"] = rwy, t, t - f["sched_sec"]

    # ---- Phase B: arrival runway crossings ---------------------------------
    for f in arrivals:
        x = crosses(f, f["runway"], single)
        if x is None:
            continue
        ready = f["actual_sec"] + f["rot"] + TAXI_TO_XING_S
        tx = rs.earliest("XING", f, x, ready)
        rs.commit("XING", f, x, tx)
        f["xing_rwy"], f["xing_sec"] = x, tx
        f["xing_wait_s"] = tx - ready
        f["ground_extra_s"] = f["xing_wait_s"] + TAXI_PENALTY_S

    # ---- Phase C: departures -----------------------------------------------
    departures = sorted((f for f in flights if f["movement"] == "DEP"),
                        key=lambda f: (f["sched_sec"], f["flight_no"]))
    for f in departures:
        def plan(r, f=f):
            """(runway time, crossing time or None) for departing from r."""
            x = crosses(f, r, single)
            if x is None:
                return rs.earliest("DEP", f, r, f["sched_sec"]), None
            at_rwy = f["sched_sec"] + TAXI_PENALTY_S          # longer taxi route
            tx = rs.earliest("XING", f, x, at_rwy - TAXI_AFTER_XING_S)
            ready = max(at_rwy, tx + XING_BLOCK_S + TAXI_AFTER_XING_S)
            return rs.earliest("DEP", f, r, ready), tx
        rwy, (t, tx) = choose(f, "DEP", plan)
        if tx is not None:
            x = crosses(f, rwy, single)
            # re-check the crossing slot against anything committed meanwhile
            tx = rs.earliest("XING", f, x, tx)
            rs.commit("XING", f, x, tx)
            f["xing_rwy"], f["xing_sec"] = x, tx
            f["xing_wait_s"] = tx - (f["sched_sec"] + TAXI_PENALTY_S - TAXI_AFTER_XING_S)
            t = rs.earliest("DEP", f, rwy, max(t, tx + XING_BLOCK_S + TAXI_AFTER_XING_S))
        rs.commit("DEP", f, rwy, t)
        f["runway"], f["actual_sec"], f["delay_s"] = rwy, t, t - f["sched_sec"]
    return rs

# ============================================================================
# 11. METRICS
# ============================================================================
def percentile(xs, p):
    """Linear-interpolated percentile (p in 0..100) of a list."""
    if not xs:
        return 0.0
    s = sorted(xs)
    k = (len(s) - 1) * p / 100.0
    lo, hi = int(math.floor(k)), int(math.ceil(k))
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def hourly(flights):
    """(demand per scheduled hour, served per runway-time hour)."""
    demand, served = {}, {}
    for f in flights:
        dh = f["sched_sec"] // 3600
        sh = int(f["actual_sec"] // 3600)
        demand[dh] = demand.get(dh, 0) + 1
        served[sh] = served.get(sh, 0) + 1
    return demand, served


def collect_metrics(flights, rs, scenario, case):
    """The headline numbers for one run."""
    arr = [f for f in flights if f["movement"] == "ARR"]
    dep = [f for f in flights if f["movement"] == "DEP"]
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    demand, served = hourly(flights)
    peak_hr = max(demand, key=demand.get)
    late = [f for f in flights if f["actual_sec"] > OP_END_S]
    xing = [f for f in flights if f["xing_rwy"]]
    return {
        "scenario": scenario, "case": case,
        "total": len(flights), "arr": len(arr), "dep": len(dep),
        "avg_dep": avg([f["delay_s"] for f in dep]),
        "avg_arr": avg([f["delay_s"] for f in arr]),
        "p95_dep": percentile([f["delay_s"] for f in dep], 95),
        "p95_arr": percentile([f["delay_s"] for f in arr], 95),
        "max_dep": max([f["delay_s"] for f in dep], default=0),
        "max_arr": max([f["delay_s"] for f in arr], default=0),
        "peak_hr": peak_hr, "peak_cnt": demand[peak_hr],
        "peak_served": max(served.values()),
        "load": {n: sum(1 for f in flights if f["runway"] == n) for n in rs.names},
        "crossings": len(xing),
        "avg_xing_wait": avg([f["xing_wait_s"] for f in xing]),
        "avg_arr_ground_extra": avg([f["ground_extra_s"] for f in arr]),
        "curfew_total": len(late),
        "curfew_arr": sum(1 for f in late if f["movement"] == "ARR"),
        "curfew_dep": sum(1 for f in late if f["movement"] == "DEP"),
        "last_movement": max(f["actual_sec"] for f in flights),
    }


def mins(s):
    s = int(round(s)); return f"{s // 60}m{s % 60:02d}s"


def report(m, flights):
    """Print one run's metrics."""
    print("=" * 66)
    print(f"  SCENARIO: {m['scenario']}   DEMAND CASE: {m['case']}")
    if m["scenario"] in REQUIRES_16R_EQUIPPED:
        print("  [16R-equipped counterfactual: requires 16R approach aids]")
    print("=" * 66)
    print(f"Total movements     : {m['total']} (ARR {m['arr']}, DEP {m['dep']})")
    print(f"Runway load         : {m['load']}")
    print(f"Avg / P95 / max dep delay   : {mins(m['avg_dep'])} / {mins(m['p95_dep'])} / {mins(m['max_dep'])}")
    print(f"Avg / P95 / max arr holding : {mins(m['avg_arr'])} / {mins(m['p95_arr'])} / {mins(m['max_arr'])}")
    print(f"Runway crossings    : {m['crossings']} (avg wait {m['avg_xing_wait']:.0f} s)")
    print(f"Curfew breaches     : {m['curfew_total']} after 22:00 "
          f"(ARR {m['curfew_arr']}, DEP {m['curfew_dep']}); last movement {_scn_time(m['last_movement'])}")
    print(f"Peak DEMAND hour    : {m['peak_hr']:02d}:00 with {m['peak_cnt']} movements; "
          f"busiest served hour {m['peak_served']}")
    demand, served = hourly(flights)
    print("\nHour | demand | served")
    for hh in sorted(set(demand) | set(served)):
        print(f"  {hh:02d}:00 | {demand.get(hh, 0):4d}  | {served.get(hh, 0):4d}  {'#' * served.get(hh, 0)}")

# ============================================================================
# 12. SATURATION CAPACITY  (validation against the official hourly values)
# ============================================================================
def saturation_capacity(scenario, base=None, rate_hr=90, hours=3):
    """
    Maximum hourly throughput with the present fleet mix: arrivals and
    departures are released alternately at `rate_hr` movements/hour (far above
    capacity) for `hours`; the movements served in hour 2 (steady state) are
    counted. Compare with 35/hr (pre-2019), 38/hr (2019) and 40/hr (2025).
    """
    pres = build_demand(base or read_csv(INPUT_CSV), "PRESENT")
    arrs = [f for f in pres if f["movement"] == "ARR"]
    deps = [f for f in pres if f["movement"] == "DEP"]
    stream, n = [], int(rate_hr * hours)
    for i in range(n):
        src = (arrs if i % 2 == 0 else deps)[(i // 2) % (len(arrs) if i % 2 == 0 else len(deps))]
        f = dict(src)
        f["flight_no"] = f"SAT{i}"
        f["sched_sec"] = OP_START_S + int(i * 3600 / rate_hr)
        stream.append(f)
    sequence(stream, scenario)
    w0, w1 = OP_START_S + 3600, OP_START_S + 7200
    served = [f for f in stream if w0 <= f["actual_sec"] < w1]
    return (len(served), sum(1 for f in served if f["movement"] == "ARR"),
            sum(1 for f in served if f["movement"] == "DEP"))

# ============================================================================
# 13. BLUESKY SCENARIO (.scn) GENERATION + HEADLESS RUN
# ============================================================================
def _scn_time(s):
    s = int(s); return f"{(s // 3600) % 24:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}.00"


def _point_on_final(lat, lon, dist_nm, brg):
    """A point dist_nm before the threshold along the approach course."""
    recip = math.radians((brg + 180) % 360); d = dist_nm / 3440.065
    la, lo = math.radians(lat), math.radians(lon)
    la2 = math.asin(math.sin(la) * math.cos(d) + math.cos(la) * math.sin(d) * math.cos(recip))
    lo2 = lo + math.atan2(math.sin(recip) * math.sin(d) * math.cos(la),
                          math.cos(d) - math.sin(la) * math.sin(la2))
    return math.degrees(la2), math.degrees(lo2)


def write_scn(flights, path):
    """Write a native BlueSky .scn: one CRE per flight at its sequenced time.
    Follow-up commands run 2 s after the CRE so the aircraft already exists."""
    lines = ["# Fukuoka runway-capacity scenario (times JST)", "00:00:00.00>DT 1"]
    for f in sorted(flights, key=lambda x: x["actual_sec"]):
        t = _scn_time(f["actual_sec"])                 # creation time
        t2 = _scn_time(f["actual_sec"] + 2)            # +2 s: aircraft exists now
        tlat, tlon = THR.get(f["runway"], THR[RWY_EAST])
        typ = f["icao_type"]                           # real (inferred) ICAO type
        if f["movement"] == "ARR":
            la, lo = _point_on_final(tlat, tlon, 15.0, RWY_HEADING)   # 15 NM final
            lines += [f"{t}>CRE {f['flight_no']} {typ} {la:.5f} {lo:.5f} {RWY_HEADING:.0f} 5000 180",
                      f"{t2}>DEST {f['flight_no']} {tlat:.5f} {tlon:.5f}"]
        else:
            lines += [f"{t}>CRE {f['flight_no']} {typ} {tlat:.5f} {tlon:.5f} {RWY_HEADING:.0f} 0 0",
                      f"{t2}>SPD {f['flight_no']} 250", f"{t2}>ALT {f['flight_no']} 10000"]
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def run_bluesky(scn_path, step_dt=5):
    """Execute the .scn headlessly by injecting timed commands."""
    import re, io, contextlib
    import bluesky as bs
    bs.init(mode="sim", detached=True)                 # headless, no GUI
    from bluesky import stack, sim, traf
    stack.stack("OP"); stack.stack(f"DT {step_dt}")
    pat = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?>(.*)$")
    cmds = []
    for line in open(scn_path):
        m = pat.match(line.strip())
        if m:
            h, mn, s, c = m.groups()
            cmds.append((int(h) * 3600 + int(mn) * 60 + int(s), c))
    cmds.sort(key=lambda x: x[0])
    i = 0; peak = 0; t = 0; end = cmds[-1][0] + 300
    with contextlib.redirect_stderr(io.StringIO()):
        while t <= end:
            while i < len(cmds) and cmds[i][0] <= t:
                stack.stack(cmds[i][1]); i += 1
            sim.step(); peak = max(peak, traf.ntraf); t += step_dt
    print(f"[BlueSky] injected {len(cmds)} commands; peak concurrent aircraft {peak}")

# ============================================================================
# 14. OUTPUT FILES
# ============================================================================
def run_tag(scenario, case):
    return f"{scenario}_{case}"


def save_results(flights, scenario, case):
    path = os.path.join(BASE_DIR, f"results_{run_tag(scenario, case)}.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["flight_no", "movement", "sector", "icao_type", "wake", "wtg",
                    "runway", "sched", "actual", "delay_s", "rot_s",
                    "crosses", "xing_wait_s", "ground_extra_s"])
        for f in sorted(flights, key=lambda x: x["actual_sec"]):
            w.writerow([f["flight_no"], f["movement"], f["sector"], f["icao_type"],
                        f["wake"], f["wtg"], f["runway"], _scn_time(f["sched_sec"]),
                        _scn_time(f["actual_sec"]), int(round(f["delay_s"])),
                        round(f["rot"], 1), f["xing_rwy"] or "",
                        int(round(f["xing_wait_s"])), int(round(f["ground_extra_s"]))])
    print(f"Results written: {path}")


COMPARISON_FIELDS = [
    "scenario", "case", "total", "arrivals", "departures",
    "avg_dep_delay_s", "avg_arr_hold_s", "p95_dep_delay_s", "p95_arr_hold_s",
    "max_dep_delay_s", "max_arr_hold_s", "peak_demand_hour", "peak_demand_count",
    "peak_served_count", "runway_load", "crossings", "avg_crossing_wait_s",
    "avg_arr_ground_extra_s", "curfew_breaches", "curfew_arr", "curfew_dep",
    "last_movement", "saturation_mvts_hr", "requires_16R_equipped",
]


def comparison_row(m):
    return {
        "scenario": m["scenario"], "case": m["case"], "total": m["total"],
        "arrivals": m["arr"], "departures": m["dep"],
        "avg_dep_delay_s": round(m["avg_dep"]), "avg_arr_hold_s": round(m["avg_arr"]),
        "p95_dep_delay_s": round(m["p95_dep"]), "p95_arr_hold_s": round(m["p95_arr"]),
        "max_dep_delay_s": round(m["max_dep"]), "max_arr_hold_s": round(m["max_arr"]),
        "peak_demand_hour": f"{m['peak_hr']:02d}:00", "peak_demand_count": m["peak_cnt"],
        "peak_served_count": m["peak_served"], "runway_load": m["load"],
        "crossings": m["crossings"], "avg_crossing_wait_s": round(m["avg_xing_wait"]),
        "avg_arr_ground_extra_s": round(m["avg_arr_ground_extra"]),
        "curfew_breaches": m["curfew_total"], "curfew_arr": m["curfew_arr"],
        "curfew_dep": m["curfew_dep"], "last_movement": _scn_time(m["last_movement"]),
        "saturation_mvts_hr": m.get("saturation", ""),
        "requires_16R_equipped": "yes" if m["scenario"] in REQUIRES_16R_EQUIPPED else "no",
    }


def write_comparison(all_metrics, case):
    """One comparison CSV per demand case: one row per scenario."""
    path = os.path.join(BASE_DIR, f"comparison_all_scenarios_{case}.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COMPARISON_FIELDS)
        w.writeheader()
        for m in all_metrics:
            w.writerow(comparison_row(m))
    print(f"\nComparison summary written: {path}")


def print_comparison_table(all_metrics, case):
    print("\n" + "=" * 104)
    print(f"  SIDE-BY-SIDE COMPARISON  (demand case {case})   delays in SECONDS   * = needs 16R equipped")
    print("=" * 104)
    print(f"{'scenario':<30}{'total':>6}{'avg dep':>9}{'avg arr':>9}{'p95 dep':>9}"
          f"{'p95 arr':>9}{'xings':>7}{'curfew':>8}{'sat/hr':>8}{'16R?':>6}")
    print("-" * 104)
    for m in all_metrics:
        flag = "*" if m["scenario"] in REQUIRES_16R_EQUIPPED else ""
        print(f"{m['scenario']:<30}{m['total']:>6}{round(m['avg_dep']):>9}{round(m['avg_arr']):>9}"
              f"{round(m['p95_dep']):>9}{round(m['p95_arr']):>9}{m['crossings']:>7}"
              f"{m['curfew_total']:>8}{str(m.get('saturation', '')):>8}{flag:>6}")
    print("-" * 104)

# ============================================================================
# 15. MAIN
# ============================================================================
def run_one(scenario, case="PRESENT", do_bluesky=False, do_save=False, quiet=False,
            base=None):
    """Run a single scenario: sequence, report, write .scn, optional sim/save."""
    flights = build_demand(base or read_csv(INPUT_CSV), case)   # fresh data each run
    rs = sequence(flights, scenario)
    m = collect_metrics(flights, rs, scenario, case)
    m["saturation"] = saturation_capacity(scenario, base)[0]
    if not quiet:
        report(m, flights)
    scn = os.path.join(BASE_DIR, f"{run_tag(scenario, case)}.scn")
    write_scn(flights, scn)
    if not quiet:
        print(f"\nBlueSky scenario written: {scn}")
    if do_bluesky:
        run_bluesky(scn)
    if do_save:
        save_results(flights, scenario, case)
    return m


def main():
    global ROT_FACTOR
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1_CURRENT_AIP", choices=list(POLICIES))
    ap.add_argument("--case", default="PRESENT", choices=CASES,
                    help="demand case: PRESENT, FY2035_MID (223k/yr), FY2035_HIGH (240k/yr)")
    ap.add_argument("--all", action="store_true",
                    help="run EVERY scenario, save each + a comparison CSV")
    ap.add_argument("--all-cases", action="store_true",
                    help="with --all, run all three demand cases")
    ap.add_argument("--saturation", action="store_true",
                    help="print the maximum hourly throughput of every scenario")
    ap.add_argument("--rot-factor", type=float, default=1.0,
                    help="scale all ROT means (sensitivity, e.g. 1.25)")
    ap.add_argument("--bluesky", action="store_true", help="also run headless BlueSky")
    ap.add_argument("--save", action="store_true", help="write per-flight results CSV")
    args = ap.parse_args()
    ROT_FACTOR = args.rot_factor

    base = read_csv(INPUT_CSV)
    if args.saturation:
        print("Saturation capacity (present fleet mix, movements served in a saturated hour)")
        for sc in POLICIES:
            tot, a, d = saturation_capacity(sc, base)
            print(f"  {sc:<30} {tot:>3}/hr  (ARR {a}, DEP {d})")
        print("Official slot values: 35/hr pre-2019, 38/hr 2019, 40/hr 2025, 45/hr MLIT target")
        return
    if args.all:
        cases = CASES if args.all_cases else [args.case]
        for case in cases:
            all_metrics = []
            for sc in POLICIES:
                all_metrics.append(run_one(sc, case, do_bluesky=args.bluesky,
                                           do_save=True, base=base))
                print()
            write_comparison(all_metrics, case)
            print_comparison_table(all_metrics, case)
    else:
        run_one(args.scenario, args.case, do_bluesky=args.bluesky,
                do_save=args.save, base=base)


if __name__ == "__main__":
    main()
