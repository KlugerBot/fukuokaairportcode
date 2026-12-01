"""
Shared configuration for the Fukuoka runway-capacity simulation.

All physical/regulatory constants live here so every scenario uses the same,
sourced values. See docs/REFERENCES.md for the citation of each number.
"""

# --- Airport geometry (AIP Japan RJFF AD2.12, eff. 20 MAR 2025) ------------
FUK_LAT = 33.585                 # airport reference latitude  (deg N)
FUK_LON = 130.451                # airport reference longitude (deg E)
FUK_ELEV_FT = 30                 # field elevation (ft)

# Two parallel runways. True bearing 150.24 deg = runway "16" direction.
RWY_HEADING = 150.24             # preferential landing/departure direction (deg true)

# Runway identifiers used throughout the model.
RWY_EAST = "16L"                 # 2800 m, east side, original runway
RWY_WEST = "16R"                 # 2500 m, west side, new 2nd runway (210 m away)

# Threshold coordinates (deg) from AIP AD2.12, used to place aircraft realistically.
THR = {
    "16L": (33.59692, 130.44319),   # 33 35 48.91 N, 130 26 35.47 E
    "16R": (33.59597, 130.44122),   # 33 35 45.49 N, 130 26 28.39 E
}
RWY_SPACING_M = 211              # computed centre-line spacing (< 762 m floor)

# --- Operating window (AIP AD2.20 §1.1) ------------------------------------
OP_START_HHMM = "07:00"          # first movement allowed (JST)
OP_END_HHMM = "22:00"            # curfew start (JST)

# --- ICAO Doc 4444 PANS-ATM Ch.8 §8.7.4 Table 8-1: distance wake minima -----
# Key = (leading_category, following_category); value = required in-trail gap (NM).
# Only pairs with a WAKE-specific minimum are listed; all other pairs use the
# baseline terminal radar separation BASE_SEP_NM below.
WAKE_SEP_NM = {
    ("H", "H"): 4.0,             # Heavy behind Heavy
    ("H", "M"): 5.0,             # Medium behind Heavy
    ("H", "L"): 6.0,             # Light behind Heavy (no Light at FUK, kept for completeness)
    ("M", "L"): 5.0,             # Light behind Medium
}
BASE_SEP_NM = 3.0                # baseline ATS surveillance separation in the TMA (NM)

# --- Approach/þroughput assumptions ----------------------------------------
# Final-approach ground speed by wake category (kt). Used to turn a required
# in-trail DISTANCE (NM) into a time gap between successive landings.
APPROACH_SPEED_KT = {
    "H": 150,                    # heavies fly the final a touch faster
    "M": 140,                    # narrowbodies / regionals
    "L": 120,
}

# Runway occupancy time (seconds) -- time a single aircraft "uses" the runway.
# From the Changi study these were similar for arr/dep; we use representative
# values and keep them explicit so they can be tuned.
ROT_ARRIVAL_S = 60               # landing roll + vacate
ROT_DEPARTURE_S = 60             # line-up + take-off roll

# Minimum spacing between two successive DEPARTURES on the same runway (s).
# Departures are time-separated (radar sep not yet established on climb).
DEP_SEP_S = {
    ("H", "H"): 120,
    ("H", "M"): 120,
    ("M", "H"): 90,
    ("M", "M"): 90,
}
DEP_SEP_DEFAULT_S = 90

# --- Capacity benchmarks for sanity-checking (official FUK figures) ---------
BENCHMARK_HR = {
    "current_35": 35,            # current runway processing capacity (/hr)
    "taxiway_38": 38,            # after parallel-taxiway doubling
    "two_rwy_40": 40,            # after 2nd runway
}
