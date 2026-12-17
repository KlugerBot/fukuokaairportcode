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
        python fukuoka_bluesky_sim.py --save          # also write results CSV
        python fukuoka_bluesky_sim.py --wake wtg      # ICAO 7-group wake (JCAB eWTS)
        python fukuoka_bluesky_sim.py --seq cps       # constrained position shifting
        python fukuoka_bluesky_sim.py --mc 100        # + Monte Carlo replications
        python fukuoka_bluesky_sim.py --study --all-cases --mc 100   # full matrix
        python fukuoka_bluesky_sim.py --bluesky       # closed-loop BlueSky check
        python fukuoka_bluesky_sim.py --verify-optimized             # all eWTS+CPS runs

TIER 2 adds the ICAO 7-group wake matrix, Monte Carlo (ROT, readiness and
delivery error) with P95 delay, ROT-limited go-around probability and curfew
risk, and CPS arrival sequencing (Balakrishnan & Chandran 2010).
TIER 3 adds OpenAP fuel/CO2 from delay and a closed-loop BlueSky check
(arrivals timed to cross the threshold on schedule, ASAS loss-of-separation
count, per-pair distance check).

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
        ARR-DEP  no simultaneous landing and take-off at FUK (MLIT/Fukuoka
                 committee material): a departure on the other runway rolls
                 only after the arrival has vacated; behind a landing Heavy
                 the departure wake time applies (wake drift across 210 m).
        DEP-ARR  the arrival on the other runway must still be >= 2 NM out
                 when the departure starts its roll, and the departure must
                 be airborne before the arrival crosses the threshold.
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
# ICAO 7-group wake turbulence groups (WTG, PANS-ATM since Nov 2020; JCAB
# eWTS at RJTT/RJAA since 4 Nov 2020). Source: ICAO APAC eWTS webinar 2023,
# "ICAO Wake Turbulence Groups", distance-based arrival minima (NM) and
# time-based departure minima (s). Pairs not listed: no wake minimum.
WTG_ARR_NM = {
    ("A", "B"): 4.0, ("A", "C"): 5.0, ("A", "D"): 5.0, ("A", "E"): 6.0, ("A", "F"): 6.0, ("A", "G"): 8.0,
    ("B", "B"): 3.0, ("B", "C"): 4.0, ("B", "D"): 4.0, ("B", "E"): 5.0, ("B", "F"): 5.0, ("B", "G"): 7.0,
    ("C", "D"): 3.0, ("C", "E"): 3.5, ("C", "F"): 3.5, ("C", "G"): 6.0,
    ("D", "G"): 4.0, ("E", "G"): 4.0,
}
WTG_DEP_S = {
    ("A", "B"): 100, ("A", "C"): 120, ("A", "D"): 140, ("A", "E"): 160, ("A", "F"): 160, ("A", "G"): 180,
    ("B", "D"): 100, ("B", "E"): 120, ("B", "F"): 120, ("B", "G"): 140,
    ("C", "D"): 80, ("C", "E"): 100, ("C", "F"): 100, ("C", "G"): 120,
    ("D", "G"): 120, ("E", "G"): 100,
}
WAKE_GENERATORS_WTG = {"A", "B", "C"}                 # = legacy SUPER/HEAVY
WAKE_SCHEMES = ["legacy", "wtg"]
WAKE_SCHEME = "legacy"                                # "legacy" (ICAO 3-class) or "wtg" (eWTS)
MRS_NM = 3.0                                          # minimum radar separation on final
DEP_BASE_S = 90                                       # same-runway dep-dep, no wake minimum
                                                      #   (radar/SID separation; model assumption
                                                      #   kept from the previous FUK model)
CROSS_DEP_BASE_S = 60                                 # CSPR dep-dep, no wake minimum (ICAO WTG
                                                      #   guidance: 60 s reference when undefined)
ARR_BUFFER_S = 18.0                                   # controller spacing buffer on final =
                                                      #   IAT sigma "no metering" (Sekine et al.
                                                      #   2021, Table 3, after FAA)
COMMON_PATH_NM = 6.0                                  # common final approach flown at Vat (speed
                                                      #   control ends near the final approach fix;
                                                      #   assumption, typical 5-8 NM)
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
TAXI_AFTER_XING_S = 20.0                              # departure: crossing -> line-up point
TAXI_PENALTY_S = 60.0                                 # extra ground time of a cross-apron routing
                                                      #   with no wait, crossing INCLUDED. Same for
                                                      #   arrivals and departures; any wait for a
                                                      #   gap in the crossed runway is added on top.
                                                      #   Both are logged in ground_extra_s.
# Departure crossing timeline (no wait): reaches hold-short at
#   ready + TAXI_PENALTY_S - XING_BLOCK_S - TAXI_AFTER_XING_S  (= ready + 0 s),
# crosses for XING_BLOCK_S (40 s), taxis TAXI_AFTER_XING_S (20 s), and is at
# the runway at ready + TAXI_PENALTY_S (60 s).
assert TAXI_PENALTY_S >= XING_BLOCK_S + TAXI_AFTER_XING_S, "crossing must fit in the taxi penalty"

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
# 4b. MONTE CARLO  (Tier 2: stochastic ROT, arrival-time jitter, go-around risk)
# ============================================================================
MC_SEED = 7                                           # base seed; replication r uses MC_SEED + r
ARR_READY_SD_S = 300.0                                # arrival readiness at the final-approach fix
                                                      #   vs schedule, sd (s) (assumption)
DEP_READY_SD_S = 180.0                                # departure readiness at the runway, sd (s)
                                                      #   (assumption)
READY_CLIP_SD = 3.0                                   # truncate jitter at +-3 sd
DELIVERY_SD_S = ARR_BUFFER_S / math.sqrt(2.0)         # per-aircraft threshold delivery error, so the
                                                      #   pair inter-arrival time has sd = IAT sigma
                                                      #   (18 s; Sekine et al. 2021)
GA_LIMIT = 0.005                                      # Japan: simultaneous runway occupancy must stay
                                                      #   below 0.5% of arrivals (Sekine et al. 2021)


def draw_stochastic(flights, rng):
    """Sample ROT, readiness and threshold delivery error for one replication."""
    for f in flights:
        mu, sg = lognormal_params(f["rot_mean"], f["rot_sd"])
        f["rot"] = rng.lognormvariate(mu, sg)           # realised ROT (s)
        sd = ARR_READY_SD_S if f["movement"] == "ARR" else DEP_READY_SD_S
        e = max(-READY_CLIP_SD, min(READY_CLIP_SD, rng.gauss(0.0, 1.0))) * sd
        f["ready_sec"] = max(OP_START_S, f["sched_sec"] + e)   # nothing before 07:00
        f["delivery_err"] = rng.gauss(0.0, DELIVERY_SD_S) if f["movement"] == "ARR" else 0.0


def draw_deterministic(flights):
    """Means, no jitter (the deterministic run)."""
    for f in flights:
        f["rot"] = f["rot_mean"]
        f["ready_sec"] = f["sched_sec"]
        f["delivery_err"] = 0.0

# ============================================================================
# 4c. FUEL BURN AND CO2  (Tier 3; OpenAP, Sun et al. 2020)
# ============================================================================
# Airborne holding: OpenAP FuelFlow.enroute() in level flight at HOLD_ALT_FT
# and HOLD_CAS_KT at LANDING_MASS_FRAC x MTOW. Ground delay: idle/taxi thrust
# (7% of rated thrust, ICAO Annex 16 Vol II LTO cycle) via FuelFlow.at_thrust().
# CO2 = 3.16 kg per kg of fuel (OpenAP Emission).
OPENAP_TYPE = {                                       # OpenAP model used per type
    "B738": "B738", "A320": "A320", "B789": "B789", "A333": "A333",
    "B763": "B763",                                   # OpenAP drag synonym: B752
    "E170": "E170",                                   # drag synonym: E75L
    "CRJ7": "CRJ9",                                   # nearest CRJ in OpenAP
    "AT45": "E145", "AT46": "E145",                   # no turboprop in OpenAP: E145 proxy
}                                                     #   (overstates ATR fuel; flagged)
HOLD_ALT_FT = 8000                                    # holding level (assumption)
HOLD_CAS_KT = 210                                     # holding speed (ICAO max below FL140 is 230 kt)
LANDING_MASS_FRAC = 0.75                              # mass while holding, share of MTOW (assumption)
IDLE_THRUST_FRAC = 0.07                               # ICAO LTO idle/taxi thrust setting
GROUND_ENGINES_ON_FRAC = 1.0                          # share of departure QUEUE delay spent with
                                                      #   engines running (1.0 = upper bound; delay
                                                      #   absorbed at the gate via TSAT/A-CDM burns 0)
GROUND_ENGINES_ON_LOW = 0.3                           # sensitivity value reported alongside
                                                      #   (co2_ground_lo_t). Taxi/crossing time
                                                      #   (ground_extra_s) is always engines-on.
CO2_PER_KG_FUEL = 3.16                                # kg CO2 per kg jet fuel
_FUEL_CACHE = {}


def fuel_rates(icao):
    """(holding kg/s, ground idle kg/s) for a type; None if OpenAP is missing."""
    if icao in _FUEL_CACHE:
        return _FUEL_CACHE[icao]
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            from openap import FuelFlow, prop, aero
            ac = OPENAP_TYPE.get(icao, "B738")
            ff = FuelFlow(ac, use_synonym=True)
            a = prop.aircraft(ac, use_synonym=True)
            eng = prop.engine(a["engine"]["default"])
            tas = aero.cas2tas(HOLD_CAS_KT * aero.kts, HOLD_ALT_FT * aero.ft) / aero.kts
            hold = float(ff.enroute(mass=LANDING_MASS_FRAC * a["mtow"], tas=tas, alt=HOLD_ALT_FT))
            idle = float(ff.at_thrust(IDLE_THRUST_FRAC * eng["max_thrust"] * a["engine"]["number"]))
            _FUEL_CACHE[icao] = (hold, idle)
    except ImportError:
        _FUEL_CACHE[icao] = None
    return _FUEL_CACHE[icao]


def fuel_metrics(flights):
    """Fuel (kg) and CO2 (t) from airborne holding and ground delay, one day."""
    air = taxi = queue = 0.0                          # kg: holding, routing taxi, dep queue (engines on)
    for f in flights:
        r = fuel_rates(f["icao_type"])
        if r is None:
            return {}
        hold, idle = r
        taxi += f["ground_extra_s"] * idle                  # crossing wait + extra taxi (ARR and DEP)
        if f["movement"] == "ARR":
            air += max(0.0, f["delay_s"]) * hold            # holding before the threshold
        else:
            queue += max(0.0, f["delay_s"]) * idle          # runway queue, if engines run throughout
    k = CO2_PER_KG_FUEL / 1000.0                            # kg fuel -> t CO2
    ground = taxi + queue * GROUND_ENGINES_ON_FRAC
    ground_lo = taxi + queue * GROUND_ENGINES_ON_LOW
    return {"fuel_air_kg": air, "fuel_ground_kg": ground,
            "co2_air_t": air * k, "co2_ground_t": ground * k,
            "co2_total_t": (air + ground) * k,
            "co2_ground_lo_t": ground_lo * k, "co2_total_lo_t": (air + ground_lo) * k}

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
    f["ready_sec"] = f["sched_sec"]                    # ready time = schedule (deterministic)
    f["delivery_err"] = 0.0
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
    """Distance minimum between two arrivals (wake scheme + MRS)."""
    if WAKE_SCHEME == "wtg":
        return max(MRS_NM, WTG_ARR_NM.get((lead["wtg"], follow["wtg"]), 0.0))
    return max(MRS_NM, LEGACY_ARR_NM.get((lead["wake"], follow["wake"]), 0.0))


def _dep_wake_s(lead, follow):
    """Departure wake minimum (s), 0 if the pair has none."""
    if WAKE_SCHEME == "wtg":
        return WTG_DEP_S.get((lead["wtg"], follow["wtg"]), 0.0)
    return LEGACY_DEP_S.get((lead["wake"], follow["wake"]), 0.0)


def _is_wake_generator(f):
    if WAKE_SCHEME == "wtg":
        return f["wtg"] in WAKE_GENERATORS_WTG
    return f["wake"] in WAKE_GENERATORS_LEGACY


def _nm_to_s(nm, f):
    """Time for flight f to fly nm at its approach speed."""
    return nm / f["vat_kt"] * 3600.0


def _arr_pair_s(sep_nm, lead, follow):
    """
    Threshold time gap that keeps `sep_nm` between two arrivals over the whole
    common final approach (length COMMON_PATH_NM, each at constant Vat).
    Closing case (leader slower): the minimum distance is at the threshold,
        T = s / v_follow.
    Opening case (leader faster): the minimum is where the follower joins the
    common path, T = s / v_lead + gamma * (1/v_follow - 1/v_lead)
    (Blumstein's runway-capacity model). Found necessary by the closed-loop
    BlueSky check: the threshold-only formula let opening pairs come closer
    than the minimum further out on final.
    """
    vl, vf = lead["vat_kt"], follow["vat_kt"]
    if vl <= vf:
        return sep_nm / vf * 3600.0
    return (sep_nm / vl + COMMON_PATH_NM * (1.0 / vf - 1.0 / vl)) * 3600.0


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
            sep = _arr_pair_s(_arr_sep_nm(lf, ff), lf, ff) + ARR_BUFFER_S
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
        sep = _arr_pair_s(DIAGONAL_NM, lf, ff) + ARR_BUFFER_S
        if _is_wake_generator(lf):                     # CSPR = one runway for wake
            sep = max(sep, _arr_pair_s(_arr_sep_nm(lf, ff), lf, ff) + ARR_BUFFER_S)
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


def _sequence(flights, scenario, arrival_order=None):
    """
    Assign every movement a runway and a runway time. Delay is measured from
    each flight's ready time (= schedule in deterministic runs).

    Phase A  arrivals in order of ready time (or the given CPS order), each at the earliest time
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
    arrivals = arrival_order or sorted((f for f in flights if f["movement"] == "ARR"),
                                       key=lambda f: (f["ready_sec"], f["flight_no"]))
    for f in arrivals:
        rwy, (t, _) = choose(f, "ARR",
                             lambda r, f=f: (rs.earliest("ARR", f, r, f["ready_sec"]), None))
        rs.commit("ARR", f, rwy, t)
        f["runway"], f["actual_sec"], f["delay_s"] = rwy, t, t - f["ready_sec"]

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
                        key=lambda f: (f["ready_sec"], f["flight_no"]))
    for f in departures:
        hold_short = f["ready_sec"] + TAXI_PENALTY_S - XING_BLOCK_S - TAXI_AFTER_XING_S

        def plan(r, f=f):
            """(runway time, crossing time or None) for departing from r."""
            x = crosses(f, r, single)
            if x is None:
                return rs.earliest("DEP", f, r, f["ready_sec"]), None
            tx = rs.earliest("XING", f, x, hold_short)
            at_rwy = tx + XING_BLOCK_S + TAXI_AFTER_XING_S   # >= ready + TAXI_PENALTY_S
            return rs.earliest("DEP", f, r, at_rwy), tx
        rwy, (t, tx) = choose(f, "DEP", plan)
        at_rwy = f["ready_sec"]                           # ready at the runway, no crossing
        if tx is not None:
            x = crosses(f, rwy, single)
            # re-check the crossing slot against anything committed meanwhile
            tx = rs.earliest("XING", f, x, tx)
            rs.commit("XING", f, x, tx)
            f["xing_rwy"], f["xing_sec"] = x, tx
            f["xing_wait_s"] = tx - hold_short
            at_rwy = tx + XING_BLOCK_S + TAXI_AFTER_XING_S
            f["ground_extra_s"] = at_rwy - f["ready_sec"]  # = TAXI_PENALTY_S + crossing wait
            t = rs.earliest("DEP", f, rwy, max(t, at_rwy))
        rs.commit("DEP", f, rwy, t)
        # delay_s = runway queue only (as for arrivals); routing cost is in ground_extra_s
        f["runway"], f["actual_sec"], f["delay_s"] = rwy, t, t - at_rwy
    return rs


def sequence(flights, scenario, seq="fcfs", k=None):
    """
    Sequence with first-come-first-served arrivals ("fcfs") or with the
    constrained-position-shifting arrival order ("cps", max shift k). The CPS
    schedule is kept only if it lowers total arrival delay; otherwise the FCFS
    schedule is returned (FCFS is always a feasible CPS order).
    """
    if seq == "fcfs":
        return _sequence(flights, scenario)
    order = cps_order(flights, scenario, k if k is not None else CPS_K)
    rs = _sequence(flights, scenario, arrival_order=order)
    cps_delay = sum(f["delay_s"] for f in flights if f["movement"] == "ARR")
    snap = {id(f): dict(f) for f in flights}
    rs_f = _sequence(flights, scenario)
    fcfs_delay = sum(f["delay_s"] for f in flights if f["movement"] == "ARR")
    if cps_delay < fcfs_delay - 1e-6:
        for f in flights:                              # restore the CPS schedule
            f.update(snap[id(f)])
        return rs
    return rs_f

# ============================================================================
# 10b. CONSTRAINED POSITION SHIFTING  (Tier 2; Balakrishnan & Chandran 2010)
# ============================================================================
# Arrival sequencing with a maximum position shift k from the FCFS order,
# solved by dynamic programming over positions. State = (positions filled,
# which aircraft inside the shift window are already placed (bitmask), the
# last arrival on each runway). Objective: minimum total arrival delay. With
# release (ready) times and two coupled runways the label keeps only the last
# arrival per runway, so the DP is exact for the separation-only single-runway
# case and a high-quality heuristic otherwise; the chosen order is then
# re-timed exactly by the runway engine, and FCFS is kept if it is better.
CPS_K = 2                                              # max position shift (typical 1-3)


def cps_order(flights, scenario, k=CPS_K):
    """Return the arrival list in the CPS-optimal order."""
    arr = sorted((f for f in flights if f["movement"] == "ARR"),
                 key=lambda f: (f["ready_sec"], f["flight_no"]))
    n = len(arr)
    if n == 0 or k <= 0:
        return arr
    single = (scenario == "S0_SINGLE_PRE2025")
    names = [RWY_EAST] if single else [RWY_EAST, RWY_WEST]
    policy = POLICIES[scenario]
    ev = [{"kind": "ARR", "f": f} for f in arr]

    def land(j, last):
        """(runway, time) for arrival j given last = {rwy: (idx, t)}."""
        f = arr[j]
        def probe(r):
            t = f["ready_sec"]
            for rw, (i, ti) in last.items():
                t = max(t, ti + gap_s(ev[i], ev[j], rw == r))
            return t
        choice = policy(f, probe)
        if single or (choice is not None and choice not in names):
            choice = RWY_EAST
        if choice is None:
            home = APRON_RUNWAY[f["sector"]]
            choice = min(names, key=lambda r: (probe(r), r != home))
        return choice, probe(choice)

    # label: (total_delay, makespan, last(dict rwy->(idx,t)), parent_label, j)
    full = (1 << k) - 1                                # indices < 0 count as placed
    layer = {(full, ()): (0.0, 0.0, {}, None, None)}
    for p in range(n):
        nxt = {}
        base = p - k                                   # bit m of mask = index base + m
        for (mask, _), lab in layer.items():
            tot, mk, last, _, _ = lab
            for m in range(0, 2 * k + 1):
                j = base + m
                if j < 0 or j >= n or (m < 2 * k and mask >> m & 1):
                    continue
                nm = mask | (1 << m)
                if not nm & 1:                         # index base must be placed by now
                    continue
                rwy, t = land(j, last)
                nl = dict(last); nl[rwy] = (j, t)
                key = (nm >> 1, tuple(sorted((r, i) for r, (i, _) in nl.items())))
                cand = (tot + t - arr[j]["ready_sec"], max(mk, t), nl, lab, j)
                old = nxt.get(key)
                if old is None or (cand[0], cand[1]) < (old[0], old[1]):
                    nxt[key] = cand
        layer = nxt
    best = min(layer.values(), key=lambda lab: (lab[0], lab[1]))
    order = []
    while best is not None and best[4] is not None:
        order.append(arr[best[4]]); best = best[3]
    order.reverse()
    return order


def count_go_arounds(rs):
    """ROT-limited go-arounds: consecutive arrivals on one runway whose realised
    inter-arrival time (incl. threshold delivery error) is shorter than the
    leader's realised ROT. Returns (go-arounds, arrival pairs)."""
    ga = pairs = 0
    for r in rs.names:
        evs = rs.evs[r]
        for a, b in zip(evs, evs[1:]):
            if a["kind"] == "ARR" and b["kind"] == "ARR":
                pairs += 1
                iat = (b["t"] + b["f"]["delivery_err"]) - (a["t"] + a["f"]["delivery_err"])
                if iat < a["f"]["rot"]:
                    ga += 1
    return ga, pairs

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
        "avg_dep_ground_extra": avg([f["ground_extra_s"] for f in dep]),
        "curfew_total": len(late),
        "curfew_arr": sum(1 for f in late if f["movement"] == "ARR"),
        "curfew_dep": sum(1 for f in late if f["movement"] == "DEP"),
        "last_movement": max(f["actual_sec"] for f in flights),
        "wake_scheme": WAKE_SCHEME,
        **fuel_metrics(flights),
    }


def run_monte_carlo(base, scenario, case, reps, seq="fcfs"):
    """
    Monte Carlo replications of one scenario/case: each replication samples
    every flight's ROT (log-normal), readiness jitter and threshold delivery
    error. Returns pooled statistics:
      mc_avg_dep / mc_avg_arr   mean over replications of the daily average
      mc_p95_dep / mc_p95_arr   95th percentile over all flights x replications
      ga_prob                   ROT-limited go-arounds / consecutive arrival pairs
      curfew_mean / curfew_prob mean breaches per day / share of days with >= 1
      divert_mean / divert_prob same, arrivals only (diversion risk)
      curfew_rwy_*              breaches caused by the runway queue (ready
                                before 22:00, served after it)
    """
    flights = build_demand(base, case)
    dep_all, arr_all, avg_dep, avg_arr = [], [], [], []
    ga = pairs = 0
    late, late_arr, late_rwy = [], [], []
    co2_air, co2_ground, co2_ground_lo = [], [], []
    for r in range(reps):
        draw_stochastic(flights, random.Random(MC_SEED + r))
        rs = sequence(flights, scenario, seq)
        d = [f["delay_s"] for f in flights if f["movement"] == "DEP"]
        a = [f["delay_s"] for f in flights if f["movement"] == "ARR"]
        dep_all += d; arr_all += a
        avg_dep.append(sum(d) / len(d)); avg_arr.append(sum(a) / len(a))
        g, p = count_go_arounds(rs); ga += g; pairs += p
        lt = [f for f in flights if f["actual_sec"] > OP_END_S]
        late.append(len(lt)); late_arr.append(sum(1 for f in lt if f["movement"] == "ARR"))
        # runway-induced: ready before 22:00 but served after it (excludes flights
        # whose own lateness alone already put them past the curfew)
        late_rwy.append(sum(1 for f in lt if f["ready_sec"] <= OP_END_S))
        fm = fuel_metrics(flights)
        if fm:
            co2_air.append(fm["co2_air_t"]); co2_ground.append(fm["co2_ground_t"])
            co2_ground_lo.append(fm["co2_ground_lo_t"])
    mean = lambda xs: sum(xs) / len(xs) if xs else float("nan")
    return {
        "mc_reps": reps,
        "mc_avg_dep": mean(avg_dep), "mc_avg_arr": mean(avg_arr),
        "mc_p95_dep": percentile(dep_all, 95), "mc_p95_arr": percentile(arr_all, 95),
        "ga_prob": ga / pairs if pairs else 0.0,
        "curfew_mean": mean(late), "curfew_prob": sum(1 for x in late if x) / reps,
        "divert_mean": mean(late_arr), "divert_prob": sum(1 for x in late_arr if x) / reps,
        "curfew_rwy_mean": mean(late_rwy), "curfew_rwy_prob": sum(1 for x in late_rwy if x) / reps,
        "mc_co2_air_t": mean(co2_air), "mc_co2_ground_t": mean(co2_ground),
        "mc_co2_ground_lo_t": mean(co2_ground_lo),
    }


def mins(s):
    s = int(round(s)); return f"{s // 60}m{s % 60:02d}s"


def report(m, flights):
    """Print one run's metrics."""
    print("=" * 66)
    print(f"  SCENARIO: {m['scenario']}   DEMAND CASE: {m['case']}   "
          f"WAKE: {m.get('wake_scheme', 'legacy')}   SEQ: {m.get('seq', 'fcfs')}")
    if m["scenario"] in REQUIRES_16R_EQUIPPED:
        print("  [16R-equipped counterfactual: requires 16R approach aids]")
    print("=" * 66)
    # headline KPI: the 22:00 curfew (Tier 2)
    print(f"CURFEW (22:00)      : {m['curfew_total']} movements after 22:00 "
          f"(ARR {m['curfew_arr']} = diversion candidates)")
    if "mc_reps" in m:
        print(f"  Monte Carlo x{m['mc_reps']}: P(any breach) {m['curfew_prob']:.0%}, "
              f"mean {m['curfew_mean']:.1f}/day; P(any diversion) {m['divert_prob']:.0%}, "
              f"mean {m['divert_mean']:.1f}/day")
        print(f"  runway-induced (ready before 22:00): P(any) {m['curfew_rwy_prob']:.0%}, "
              f"mean {m['curfew_rwy_mean']:.1f}/day")
        print(f"  Monte Carlo delay  : avg dep {mins(m['mc_avg_dep'])}, P95 dep {mins(m['mc_p95_dep'])}; "
              f"avg arr {mins(m['mc_avg_arr'])}, P95 arr {mins(m['mc_p95_arr'])}")
        print(f"  ROT-limited go-around probability: {m['ga_prob']:.3%} "
              f"(Japan limit {GA_LIMIT:.1%})")
    print(f"Total movements     : {m['total']} (ARR {m['arr']}, DEP {m['dep']})")
    print(f"Runway load         : {m['load']}")
    print(f"Avg / P95 / max dep delay   : {mins(m['avg_dep'])} / {mins(m['p95_dep'])} / {mins(m['max_dep'])}")
    print(f"Avg / P95 / max arr holding : {mins(m['avg_arr'])} / {mins(m['p95_arr'])} / {mins(m['max_arr'])}")
    print(f"Runway crossings    : {m['crossings']} (avg wait {m['avg_xing_wait']:.0f} s)")
    if "co2_total_t" in m:
        print(f"Delay fuel / CO2    : airborne holding {m['fuel_air_kg']:.0f} kg, ground "
              f"{m['fuel_ground_kg']:.0f} kg -> {m['co2_total_t']:.1f} t CO2 per day (OpenAP; "
              f"{m['co2_total_lo_t']:.1f} t if only {GROUND_ENGINES_ON_LOW:.0%} of the queue "
              f"is engines-on)")
    print(f"Cross-apron routing : avg extra ground time ARR {m['avg_arr_ground_extra']:.0f} s, "
          f"DEP {m['avg_dep_ground_extra']:.0f} s per flight (taxi + crossing + wait)")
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
def saturation_capacity(scenario, base=None, rate_hr=90, hours=3, seq="fcfs"):
    """
    Maximum hourly throughput with the present fleet mix: arrivals and
    departures are released alternately at `rate_hr` movements/hour (far above
    capacity) for `hours`; the movements served in hour 2 (steady state) are
    counted. Compare with 35/hr (pre-2019), 38/hr (2019), 40/hr (2025) and the
    MLIT 45/hr target. Uses the current WAKE_SCHEME and the given sequencing
    (seq="cps" lets CPS reorder the saturated arrival stream).
    """
    pres = build_demand(base or read_csv(INPUT_CSV), "PRESENT")
    arrs = [f for f in pres if f["movement"] == "ARR"]
    deps = [f for f in pres if f["movement"] == "DEP"]
    stream, n = [], int(rate_hr * hours)
    for i in range(n):
        src = (arrs if i % 2 == 0 else deps)[(i // 2) % (len(arrs) if i % 2 == 0 else len(deps))]
        f = dict(src)
        f["flight_no"] = f"SAT{i}"
        f["sched_sec"] = f["ready_sec"] = OP_START_S + int(i * 3600 / rate_hr)
        stream.append(f)
    sequence(stream, scenario, seq)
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


# --- Closed-loop replay settings (Tier 3) -------------------------------------
ARR_SPAWN_NM = COMMON_PATH_NM                         # arrivals spawn where the model's common
                                                      #   final approach starts (6 NM)
ARR_SPAWN_ALT_FT = 1900                               # ~3 deg glide path at 6 NM (318 ft/NM)
DEP_CLEAR_S = 300                                     # departures deleted 5 min after take-off
BS_ZONE_MARGIN_NM = 0.05                              # BlueSky protected zone = diagonal - margin
BS_DT = 1.0                                           # BlueSky step for verification (s)
_BS_READY = False                                     # BlueSky initialised in this process?
BS_LEAD_S = {}                                        # measured spawn->threshold time per type
BS_CAS_KT = {}                                        # CAS BlueSky actually flies per type


def _isa_tas_kt(cas_kt, alt_ft):
    """Low-speed CAS->TAS with the ISA density ratio (no BlueSky needed)."""
    sigma = (1.0 - 6.8756e-6 * alt_ft) ** 4.2559
    return cas_kt / math.sqrt(sigma)


def arrival_lead_s(icao):
    """Seconds from spawn (ARR_SPAWN_NM out) to the threshold. Uses the value
    measured in BlueSky when available (its performance model may clamp the
    speed of slow types), otherwise the ISA estimate at Vat."""
    if icao in BS_LEAD_S:
        return BS_LEAD_S[icao]
    return ARR_SPAWN_NM / _isa_tas_kt(TYPE_INFO[icao][5], ARR_SPAWN_ALT_FT) * 3600.0


def write_scn(flights, path):
    """
    Write a native BlueSky .scn with a CRE and a DEL for every flight.
      ARR: CRE ARR_SPAWN_NM out on final at (runway time - flight time to the
           threshold), so it crosses the threshold at its sequenced time;
           DEL at the runway time (touch-down).
      DEP: CRE at the threshold at the runway time; SPD/ALT 2 s later;
           DEL DEP_CLEAR_S later, clear of the airport area.
    """
    lines = ["# Fukuoka runway-capacity scenario (times JST)",
             "# arrivals cross the threshold at their sequenced time; see fukuoka_bluesky_sim.py",
             "00:00:00.00>DT 1"]
    events = []                                        # (seconds, order, command)
    for f in flights:
        acid, typ, t = f["flight_no"], f["icao_type"], f["actual_sec"]
        tlat, tlon = THR.get(f["runway"], THR[RWY_EAST])
        if f["movement"] == "ARR":
            t0 = t - arrival_lead_s(typ)               # spawn so the threshold time matches
            la, lo = _point_on_final(tlat, tlon, ARR_SPAWN_NM, RWY_HEADING)
            events += [(t0, 0, f"CRE {acid} {typ} {la:.5f} {lo:.5f} {RWY_HEADING:.2f} "
                               f"{ARR_SPAWN_ALT_FT} {TYPE_INFO[typ][5]}"),
                       (t, 2, f"DEL {acid}")]          # touch-down
        else:
            events += [(t, 0, f"CRE {acid} {typ} {tlat:.5f} {tlon:.5f} {RWY_HEADING:.2f} 0 0"),
                       (t + 2, 1, f"SPD {acid} 250"), (t + 2, 1, f"ALT {acid} 10000"),
                       (t + DEP_CLEAR_S, 2, f"DEL {acid}")]
    for sec, _, cmd in sorted(events, key=lambda e: (e[0], e[1])):
        lines.append(f"{_scn_time(sec)}>{cmd}")
    with open(path, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    return path


def _bs_init():
    """Initialise BlueSky once per process (headless) and reset it."""
    global _BS_READY
    import io, contextlib
    import bluesky as bs
    if not _BS_READY:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            bs.init(mode="sim", detached=True)
        _BS_READY = True
    from bluesky import sim, stack
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        sim.reset()                                    # clock -> 0, no aircraft
        stack.stack("OP")                              # reset leaves BlueSky in HOLD
        sim.step()


def calibrate_bluesky_leads(types):
    """Measure, in BlueSky itself, the spawn->threshold time of every type."""
    import io, contextlib
    _bs_init()
    from bluesky import stack, sim, traf
    from bluesky.tools import geo
    tlat, tlon = THR[RWY_EAST]
    la, lo = _point_on_final(tlat, tlon, ARR_SPAWN_NM, RWY_HEADING)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        stack.stack(f"DT {BS_DT}")
        for i, typ in enumerate(types):
            stack.stack(f"CRE CAL{i} {typ} {la:.5f} {lo:.5f} {RWY_HEADING:.2f} "
                        f"{ARR_SPAWN_ALT_FT} {TYPE_INFO[typ][5]}")
        sim.step()
        t0 = sim.simt
        best = {}
        from bluesky.tools import aero
        for _ in range(int(900 / BS_DT)):
            sim.step()
            for j, acid in enumerate(traf.id):
                d = geo.kwikdist(traf.lat[j], traf.lon[j], tlat, tlon)
                if acid not in best or d < best[acid][0]:
                    best[acid] = (d, sim.simt - t0, float(traf.cas[j] / aero.kts))
    for i, typ in enumerate(types):
        BS_LEAD_S[typ] = best[f"CAL{i}"][1]
        BS_CAS_KT[typ] = best[f"CAL{i}"][2]
    return dict(BS_LEAD_S)


def verify_bluesky(flights, scn_path):
    """
    Closed-loop check of a sequenced schedule in BlueSky (headless).
      1. Arrival lead times are measured in BlueSky per type, and the .scn is
         rewritten with them, so every arrival crosses the threshold at its
         sequenced time.
      2. BlueSky conflict detection runs (ASAS ON, RESO OFF) with a protected
         zone just inside the 1.5 NM diagonal; every loss of separation
         between two arrivals is counted.
      3. Every step, the distance between each pair of airborne arrivals is
         compared with the minimum that applies to that pair (in-trail wake/MRS
         on the same runway; diagonal, or wake behind a Heavy, across runways).
    Returns a dict of verification metrics.
    """
    import re, io, contextlib
    types = sorted({f["icao_type"] for f in flights if f["movement"] == "ARR"})
    calibrate_bluesky_leads(types)
    write_scn(flights, scn_path)                       # rewrite with measured leads
    _bs_init()
    from bluesky import stack, sim, traf
    from bluesky.tools import geo
    by_id = {f["flight_no"]: f for f in flights}
    order = {f["flight_no"]: i for i, f in enumerate(sorted(
        (f for f in flights if f["movement"] == "ARR"), key=lambda f: f["actual_sec"]))}
    pat = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?>(.*)$")
    cmds = []
    for line in open(scn_path):
        m = pat.match(line.strip())
        if m and m.group(4).split()[0].upper() != "DT":
            h, mn, s, c = m.groups()
            cmds.append((int(h) * 3600 + int(mn) * 60 + int(s), c))
    cmds.sort(key=lambda x: x[0])
    zone = DIAGONAL_NM - BS_ZONE_MARGIN_NM
    start, end = cmds[0][0] - 5, cmds[-1][0] + 5
    min_pair = {}                                      # (lead, follow) -> min distance NM
    closest_thr = {}                                   # acid -> (dist NM, time)
    peak = 0
    i = 0
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        for c in (f"DT {BS_DT}", "ASAS ON", "RESO OFF", f"ZONER {zone:.2f}", "ZONEDH 1000"):
            stack.stack(c)
        sim.step()
        offset = start - sim.simt                      # map BlueSky clock to JST seconds
        for _ in range(int((end - start) / BS_DT) + 1000):
            now = sim.simt + offset
            if now > end:
                break
            while i < len(cmds) and cmds[i][0] <= now:
                stack.stack(cmds[i][1]); i += 1
            sim.step()
            peak = max(peak, traf.ntraf)
            arr_idx = [j for j, a in enumerate(traf.id) if a in order]
            for j in arr_idx:
                a = traf.id[j]
                tl = THR[by_id[a]["runway"]]
                d = geo.kwikdist(traf.lat[j], traf.lon[j], tl[0], tl[1])
                if a not in closest_thr or d < closest_thr[a][0]:
                    closest_thr[a] = (d, sim.simt + offset)
            for x in range(len(arr_idx)):
                for y in range(x + 1, len(arr_idx)):
                    ja, jb = arr_idx[x], arr_idx[y]
                    a, b = traf.id[ja], traf.id[jb]
                    if order[a] > order[b]:
                        a, b = b, a
                        ja, jb = jb, ja
                    d = geo.kwikdist(traf.lat[ja], traf.lon[ja], traf.lat[jb], traf.lon[jb])
                    if d < min_pair.get((a, b), 1e9):
                        min_pair[(a, b)] = d
        los = [tuple(p) for p in traf.cd.lospairs_all]
    los_arr = [p for p in los if all(a in order for a in p)]
    clamped = {t for t in types if BS_CAS_KT.get(t, 0) > TYPE_INFO[t][5] + 2}
    same, cross, infringe = [], [], []
    margin_all, margin_clamped = [], []               # distance minus required minimum (NM)
    infringe_clamped = 0
    for (a, b), d in min_pair.items():
        fa, fb = by_id[a], by_id[b]
        if fa["runway"] == fb["runway"]:
            req = _arr_sep_nm(fa, fb); same.append(d)
        else:
            req = DIAGONAL_NM
            if _is_wake_generator(fa):
                req = max(req, _arr_sep_nm(fa, fb))
            cross.append(d)
        is_cl = fa["icao_type"] in clamped or fb["icao_type"] in clamped
        margin_all.append(d - req)
        if is_cl:
            margin_clamped.append(d - req)            # pairs with a type BlueSky flies too fast
        if d < req - BS_ZONE_MARGIN_NM:
            infringe.append((a, b, round(d, 2), req))
            infringe_clamped += is_cl
    terr = [abs(t - by_id[a]["actual_sec"]) for a, (_, t) in closest_thr.items()]
    res = {
        "bs_arrivals": len(order), "bs_arrivals_flown": len(closest_thr),
        "bs_peak_aircraft": peak, "bs_remaining": traf.ntraf,
        "bs_los_pairs_arr": len(los_arr), "bs_los_pairs_all": len(los),
        "bs_min_same_nm": min(same) if same else float("nan"),
        "bs_min_cross_nm": min(cross) if cross else float("nan"),
        "bs_infringements": len(infringe),
        "bs_thr_time_mae_s": sum(terr) / len(terr) if terr else float("nan"),
        "bs_thr_time_max_s": max(terr) if terr else float("nan"),
        "bs_zone_nm": zone,
        "bs_speed_clamped": ",".join(f"{t}:{BS_CAS_KT[t]:.0f}kt" for t in sorted(clamped)),
        "bs_min_margin_nm": min(margin_all) if margin_all else float("nan"),
        "bs_clamped_pairs": len(margin_clamped),
        "bs_min_margin_clamped_nm": min(margin_clamped) if margin_clamped else float("nan"),
        "bs_infringements_clamped": infringe_clamped,
    }
    print(f"[BlueSky] arrivals {res['bs_arrivals_flown']}/{res['bs_arrivals']}, peak aircraft "
          f"{peak}, remaining {traf.ntraf}; LoS arrival pairs {len(los_arr)} (zone {zone:.2f} NM); "
          f"min same-runway {res['bs_min_same_nm']:.2f} NM, min cross-runway "
          f"{res['bs_min_cross_nm']:.2f} NM; infringements {len(infringe)}; threshold-time "
          f"error mean {res['bs_thr_time_mae_s']:.1f} s, max {res['bs_thr_time_max_s']:.1f} s")
    if res["bs_speed_clamped"]:
        print(f"  BlueSky flies these types faster than Vat (performance-model minimum speed): "
              f"{res['bs_speed_clamped']}; {res['bs_clamped_pairs']} pairs involve them, "
              f"min margin {res['bs_min_margin_clamped_nm']:.2f} NM "
              f"(all pairs {res['bs_min_margin_nm']:.2f} NM), "
              f"infringements on them {infringe_clamped}")
    if infringe:
        print("  first infringements:", infringe[:5])
    return res


# ============================================================================
# 14. OUTPUT FILES
# ============================================================================
DEFAULT_COMBO = ("legacy", "fcfs")                    # wake scheme, sequencing


def run_tag(scenario, case, wake="legacy", seq="fcfs"):
    """File tag; the default combination keeps the short name."""
    tag = f"{scenario}_{case}"
    return tag if (wake, seq) == DEFAULT_COMBO else f"{tag}_{wake}_{seq}"


def save_results(flights, scenario, case, wake="legacy", seq="fcfs"):
    path = os.path.join(BASE_DIR, f"results_{run_tag(scenario, case, wake, seq)}.csv")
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
    "scenario", "case", "wake_scheme", "sequencing", "total", "arrivals", "departures",
    "avg_dep_delay_s", "avg_arr_hold_s", "p95_dep_delay_s", "p95_arr_hold_s",
    "max_dep_delay_s", "max_arr_hold_s", "peak_demand_hour", "peak_demand_count",
    "peak_served_count", "runway_load", "crossings", "avg_crossing_wait_s",
    "avg_arr_ground_extra_s", "avg_dep_ground_extra_s",
    "curfew_breaches", "curfew_arr", "curfew_dep",
    "last_movement", "saturation_mvts_hr",
    "mc_reps", "mc_avg_dep_delay_s", "mc_avg_arr_hold_s", "mc_p95_dep_delay_s",
    "mc_p95_arr_hold_s", "go_around_prob", "curfew_mean", "curfew_prob",
    "divert_mean", "divert_prob", "curfew_rwy_mean", "curfew_rwy_prob",
    "fuel_air_kg", "fuel_ground_kg", "co2_air_t", "co2_ground_t", "co2_total_t",
    "co2_ground_lo_t", "co2_total_lo_t",
    "mc_co2_air_t", "mc_co2_ground_t", "mc_co2_ground_lo_t",
    "bs_arrivals", "bs_arrivals_flown", "bs_los_pairs_arr", "bs_min_same_nm",
    "bs_min_cross_nm", "bs_infringements", "bs_thr_time_mae_s", "bs_thr_time_max_s",
    "bs_min_margin_nm", "bs_min_margin_clamped_nm", "bs_infringements_clamped",
    "requires_16R_equipped",
]
_OPTIONAL_FMT = {                                      # optional columns -> format
    "fuel_air_kg": "{:.0f}", "fuel_ground_kg": "{:.0f}", "co2_air_t": "{:.2f}",
    "co2_ground_t": "{:.2f}", "co2_total_t": "{:.2f}", "mc_co2_air_t": "{:.2f}",
    "co2_ground_lo_t": "{:.2f}", "co2_total_lo_t": "{:.2f}", "mc_co2_ground_lo_t": "{:.2f}",
    "mc_co2_ground_t": "{:.2f}", "bs_arrivals": "{}", "bs_arrivals_flown": "{}",
    "bs_los_pairs_arr": "{}", "bs_min_same_nm": "{:.2f}", "bs_min_cross_nm": "{:.2f}",
    "bs_infringements": "{}", "bs_thr_time_mae_s": "{:.1f}", "bs_thr_time_max_s": "{:.1f}",
    "bs_min_margin_nm": "{:.2f}", "bs_min_margin_clamped_nm": "{:.2f}",
    "bs_infringements_clamped": "{}",
}


def comparison_row(m):
    row = {
        "scenario": m["scenario"], "case": m["case"],
        "wake_scheme": m.get("wake_scheme", "legacy"), "sequencing": m.get("seq", "fcfs"),
        "total": m["total"], "arrivals": m["arr"], "departures": m["dep"],
        "avg_dep_delay_s": round(m["avg_dep"]), "avg_arr_hold_s": round(m["avg_arr"]),
        "p95_dep_delay_s": round(m["p95_dep"]), "p95_arr_hold_s": round(m["p95_arr"]),
        "max_dep_delay_s": round(m["max_dep"]), "max_arr_hold_s": round(m["max_arr"]),
        "peak_demand_hour": f"{m['peak_hr']:02d}:00", "peak_demand_count": m["peak_cnt"],
        "peak_served_count": m["peak_served"], "runway_load": m["load"],
        "crossings": m["crossings"], "avg_crossing_wait_s": round(m["avg_xing_wait"]),
        "avg_arr_ground_extra_s": round(m["avg_arr_ground_extra"]),
        "avg_dep_ground_extra_s": round(m["avg_dep_ground_extra"]),
        "curfew_breaches": m["curfew_total"], "curfew_arr": m["curfew_arr"],
        "curfew_dep": m["curfew_dep"], "last_movement": _scn_time(m["last_movement"]),
        "saturation_mvts_hr": m.get("saturation", ""),
        "requires_16R_equipped": "yes" if m["scenario"] in REQUIRES_16R_EQUIPPED else "no",
    }
    if "mc_reps" in m:
        row.update({
            "mc_reps": m["mc_reps"],
            "mc_avg_dep_delay_s": round(m["mc_avg_dep"]), "mc_avg_arr_hold_s": round(m["mc_avg_arr"]),
            "mc_p95_dep_delay_s": round(m["mc_p95_dep"]), "mc_p95_arr_hold_s": round(m["mc_p95_arr"]),
            "go_around_prob": f"{m['ga_prob']:.5f}",
            "curfew_mean": f"{m['curfew_mean']:.2f}", "curfew_prob": f"{m['curfew_prob']:.3f}",
            "divert_mean": f"{m['divert_mean']:.2f}", "divert_prob": f"{m['divert_prob']:.3f}",
            "curfew_rwy_mean": f"{m['curfew_rwy_mean']:.2f}",
            "curfew_rwy_prob": f"{m['curfew_rwy_prob']:.3f}",
        })
    for k, fmt in _OPTIONAL_FMT.items():
        if k in m:
            row[k] = fmt.format(m[k])
    return row


def _write_rows(path, all_metrics):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COMPARISON_FIELDS)
        w.writeheader()
        for m in all_metrics:
            w.writerow(comparison_row(m))
    print(f"\nComparison summary written: {path}")


def write_comparison(all_metrics, case):
    """Default combination (legacy wake, FCFS): one row per scenario."""
    _write_rows(os.path.join(BASE_DIR, f"comparison_all_scenarios_{case}.csv"), all_metrics)


def write_study(all_metrics, case):
    """Full study matrix: one row per scenario x wake scheme x sequencing."""
    _write_rows(os.path.join(BASE_DIR, f"comparison_study_{case}.csv"), all_metrics)


def print_comparison_table(all_metrics, case):
    print("\n" + "=" * 118)
    print(f"  SIDE-BY-SIDE COMPARISON  (demand case {case})   delays in SECONDS   * = needs 16R equipped")
    print("=" * 118)
    print(f"{'scenario':<30}{'wake':>7}{'seq':>5}{'avg dep':>9}{'avg arr':>9}{'p95 dep':>9}"
          f"{'p95 arr':>9}{'xings':>7}{'curfew':>8}{'P(div)':>8}{'GA %':>8}{'sat/hr':>8}{'16R?':>5}")
    print("-" * 118)
    for m in all_metrics:
        flag = "*" if m["scenario"] in REQUIRES_16R_EQUIPPED else ""
        mc = "mc_reps" in m
        dep = m["mc_avg_dep"] if mc else m["avg_dep"]
        arr = m["mc_avg_arr"] if mc else m["avg_arr"]
        p95d = m["mc_p95_dep"] if mc else m["p95_dep"]
        p95a = m["mc_p95_arr"] if mc else m["p95_arr"]
        div = f"{m['divert_prob']:.0%}" if mc else "-"
        ga = f"{100 * m['ga_prob']:.2f}" if mc else "-"
        print(f"{m['scenario']:<30}{m.get('wake_scheme', 'legacy'):>7}{m.get('seq', 'fcfs'):>5}"
              f"{round(dep):>9}{round(arr):>9}{round(p95d):>9}{round(p95a):>9}{m['crossings']:>7}"
              f"{m['curfew_total']:>8}{div:>8}{ga:>8}{str(m.get('saturation', '')):>8}{flag:>5}")
    print("-" * 118)
    print("With Monte Carlo, delays are MC means/P95; 'curfew' is the deterministic count; "
          "P(div) = share of days with an arrival after 22:00.")

# ============================================================================
# 15. MAIN
# ============================================================================
def run_one(scenario, case="PRESENT", do_bluesky=False, do_save=False, quiet=False,
            base=None, wake="legacy", seq="fcfs", mc=0):
    """Run one scenario/case/wake/sequencing: deterministic run (+ optional
    Monte Carlo), report, write .scn, optional BlueSky and results CSV."""
    global WAKE_SCHEME
    WAKE_SCHEME = wake
    base = base or read_csv(INPUT_CSV)
    flights = build_demand(base, case)                 # fresh data each run
    draw_deterministic(flights)
    rs = sequence(flights, scenario, seq)
    m = collect_metrics(flights, rs, scenario, case)
    m["seq"] = seq
    m["saturation"] = saturation_capacity(scenario, base, seq=seq)[0]   # same wake + sequencing
    if mc:
        m.update(run_monte_carlo(base, scenario, case, mc, seq))
        draw_deterministic(flights)                    # files below = deterministic run
    if not quiet:
        report(m, flights)
    scn = os.path.join(BASE_DIR, f"{run_tag(scenario, case, wake, seq)}.scn")
    write_scn(flights, scn)
    if not quiet:
        print(f"\nBlueSky scenario written: {scn}")
    if do_bluesky:
        m.update(verify_bluesky(flights, scn))         # closed-loop check (rewrites .scn)
    if do_save:
        save_results(flights, scenario, case, wake, seq)
    return m


def main():
    global ROT_FACTOR, CPS_K, WAKE_SCHEME
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="S1_CURRENT_AIP", choices=list(POLICIES))
    ap.add_argument("--case", default="PRESENT", choices=CASES,
                    help="demand case: PRESENT, FY2035_MID (223k/yr), FY2035_HIGH (240k/yr)")
    ap.add_argument("--all", action="store_true",
                    help="run EVERY scenario, save each + a comparison CSV")
    ap.add_argument("--all-cases", action="store_true",
                    help="with --all or --study, run all three demand cases")
    ap.add_argument("--wake", default="legacy", choices=WAKE_SCHEMES,
                    help="wake separation: legacy ICAO 3-class or wtg (ICAO 7-group / JCAB eWTS)")
    ap.add_argument("--seq", default="fcfs", choices=["fcfs", "cps"],
                    help="arrival sequencing: first-come-first-served or constrained position shifting")
    ap.add_argument("--cps-k", type=int, default=CPS_K, help="CPS maximum position shift")
    ap.add_argument("--mc", type=int, default=0,
                    help="Monte Carlo replications (0 = deterministic only)")
    ap.add_argument("--study", action="store_true",
                    help="full matrix: every scenario x {legacy, wtg} x {fcfs, cps}, with --mc")
    ap.add_argument("--verify-optimized", action="store_true",
                    help="closed-loop BlueSky check of every optimised schedule (eWTS + CPS), "
                         "every scenario x case -> bluesky_verification.csv")
    ap.add_argument("--saturation", action="store_true",
                    help="print the maximum hourly throughput of every scenario")
    ap.add_argument("--rot-factor", type=float, default=1.0,
                    help="scale all ROT means (sensitivity, e.g. 1.25)")
    ap.add_argument("--bluesky", action="store_true", help="also run headless BlueSky")
    ap.add_argument("--save", action="store_true", help="write per-flight results CSV")
    args = ap.parse_args()
    ROT_FACTOR = args.rot_factor
    CPS_K = args.cps_k

    base = read_csv(INPUT_CSV)
    cases = CASES if args.all_cases else [args.case]
    if args.saturation:
        WAKE_SCHEME = args.wake
        print(f"Saturation capacity (present fleet mix, wake {args.wake}, movements served in a saturated hour)")
        for sc in POLICIES:
            tot, a, d = saturation_capacity(sc, base, seq=args.seq)
            print(f"  {sc:<30} {tot:>3}/hr  (ARR {a}, DEP {d})")
        print("Official slot values: 35/hr pre-2019, 38/hr 2019, 40/hr 2025, 45/hr MLIT target")
        return
    if args.verify_optimized:
        fields = ["scenario", "case", "wake_scheme", "sequencing", "bs_arrivals",
                  "bs_arrivals_flown", "bs_los_pairs_arr", "bs_zone_nm", "bs_min_same_nm",
                  "bs_min_cross_nm", "bs_infringements", "bs_thr_time_mae_s",
                  "bs_thr_time_max_s", "bs_peak_aircraft", "bs_remaining", "bs_speed_clamped",
                  "bs_min_margin_nm", "bs_clamped_pairs", "bs_min_margin_clamped_nm",
                  "bs_infringements_clamped"]
        path = os.path.join(BASE_DIR, "bluesky_verification.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            for case in CASES:
                for sc in POLICIES:
                    m = run_one(sc, case, do_bluesky=True, quiet=True, base=base,
                                wake="wtg", seq="cps")
                    w.writerow({k: (round(m[k], 3) if isinstance(m.get(k), float) else m.get(k, ""))
                                for k in fields if k not in ("wake_scheme", "sequencing")}
                               | {"wake_scheme": "wtg", "sequencing": "cps"})
                    fh.flush()
                    print(f"  verified {case} {sc}")
        print(f"BlueSky verification written: {path}")
        return
    if args.study:
        for case in cases:
            rows = []
            for wake in WAKE_SCHEMES:
                for seq in ("fcfs", "cps"):
                    for sc in POLICIES:
                        rows.append(run_one(sc, case, do_save=True, quiet=True, base=base,
                                            wake=wake, seq=seq, mc=args.mc))
                        print(f"  done {case} {wake} {seq} {sc}")
            write_study(rows, case)
            write_comparison([m for m in rows if (m["wake_scheme"], m["seq"]) == DEFAULT_COMBO], case)
            print_comparison_table(rows, case)
        return
    if args.all:
        for case in cases:
            all_metrics = []
            for sc in POLICIES:
                all_metrics.append(run_one(sc, case, do_bluesky=args.bluesky, do_save=True,
                                           base=base, wake=args.wake, seq=args.seq, mc=args.mc))
                print()
            if (args.wake, args.seq) == DEFAULT_COMBO:
                write_comparison(all_metrics, case)
            else:
                write_study(all_metrics, case)
            print_comparison_table(all_metrics, case)
    else:
        run_one(args.scenario, args.case, do_bluesky=args.bluesky, do_save=args.save,
                base=base, wake=args.wake, seq=args.seq, mc=args.mc)


if __name__ == "__main__":
    main()
