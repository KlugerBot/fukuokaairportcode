# Regulatory & Technical References

All separation rules, runway-operation modes, and capacity thresholds used in
this project are anchored to the following primary sources. Values are
paraphrased/condensed for compliance with source licensing; consult the
originals for authoritative text.

## 1. Wake-turbulence separation (distance-based, on approach)

**ICAO Doc 4444, PANS-ATM — Procedures for Air Navigation Services, Air
Traffic Management, Chapter 8 "ATS Surveillance Services", §8.7.3 and §8.7.4,
Table 8-1 (and Figures 8-1A/8-1B for the SUPER category).**

Distance-based minima applied when the following aircraft is on the same track
at the same level or crossing behind:

| Leading \ Following | HEAVY | MEDIUM | LIGHT |
|---------------------|-------|--------|-------|
| **HEAVY**           | 4 NM  | 5 NM   | 6 NM  |
| **MEDIUM**          |  -    |  -     | 5 NM  |
| **LIGHT**           |  -    |  -     |  -    |

- "-" = no wake-specific minimum beyond the baseline ATS surveillance
  separation (commonly 3 NM in the terminal area).
- FUK June 2023 has no SUPER (A380) and no LIGHT scheduled traffic, so the
  governing pairs are HEAVY→HEAVY (4 NM), HEAVY→MEDIUM (5 NM), and
  MEDIUM→MEDIUM / MEDIUM→HEAVY (baseline 3 NM).
- Source confirmation of Ch.8 structure/§8.7.3-4/Fig 8-1: Airservices
  Australia consolidated PANS-ATM (Doc 4444, 16th Ed., Amendment 12)
  https://www.airservicesaustralia.com/aip/current/icao/PANS-ATM_14MAY2026.pdf
- This is the same ICAO matrix the Changi study (Tee & Zhong, 2018, Fig. 2)
  adopted.

## 2. Parallel-runway operating modes (definitions)

**ICAO Doc 9643 — Manual on Simultaneous Operations on Parallel or
Near-Parallel Instrument Runways (SOIR).**
https://store.icao.int/en/manual-on-simultaneous-operations-or-parallel-or-near-parallel-instrument-runways-soir-doc-9643

Mode summary (SKYbrary, "Parallel Runway Operation",
https://skybrary.aero/articles/parallel-runway-operation):
- Mode 1 Independent parallel approaches
- Mode 2 Dependent parallel approaches (surveillance diagonal minima prescribed)
- Mode 3 Independent parallel departures
- Mode 4 Segregated parallel operations (one RWY approaches, one RWY departures)

## 3. Parallel-runway SPACING thresholds (what FUK's 211 m allows)

- **Independent parallel approaches** require centre-line spacing **>= 1 035 m
  (3 400 ft)** (reducible under conditions). ICAO Doc 9643 (store.icao.int link
  above); SKYbrary "Simultaneous Approaches to Parallel Runways"
  https://skybrary.aero/articles/simultaneous-approaches-parallel-runways
- **PRM independent close-parallel** operates only for spacing **2 500–4 300 ft
  (762–1 310 m)**. SKYbrary "Precision Runway Monitor (PRM) System"
  https://skybrary.aero/articles/precision-runway-monitor-prm-system
- **Dependent parallel approaches** (diagonal radar separation) — FAA AIM:
  "A minimum of 1.0 NM radar separation (diagonal) ... when runway centerlines
  are at least 2 500 feet but no more than 3 600 feet apart."
  http://www.faraim.org.s3-website-us-east-1.amazonaws.com/faa/aim/378/pdf.txt
- ICAO/FAA capacity model recognises "parallel runways separated by less than
  760 m (2 500 ft)" as a distinct (most-constrained) category.
  https://www.icao.int/sites/default/files/APAC/Meetings/2025/2025%20Capacity%20Assessment%20WS/Day%202/SP-05-Model-to-determine-Airport-Capacity-FAA.pdf

### Consequence for FUK
FUK runway spacing = **211 m** (computed from AIP AD2.12 threshold
coordinates; thresholds side-by-side, ~1 m along-track stagger). This is
**below the 762 m / 2 500 ft floor for ANY simultaneous dual-runway arrivals**
(independent OR standard dependent). Therefore:
- Independent operation (Changi scenarios 2d/2e) is **not permitted** at FUK.
- Simultaneous dual-runway landings are **not credited**; arrivals are modelled
  in-trail on a single arrival runway (16L/34R), with the second runway
  providing parallel DEPARTURE throughput.

## 4. Fukuoka operational facts

**AIP Japan, RJFF (Fukuoka) AD 2, effective 20 MAR 2025** (file:
"4. FUK Aeronautical Information Publication.pdf", on repo main). Extracts
saved in docs/aip_extract_*.txt.

- AD2.12 Runway physical characteristics: 16L/34R = 2800x60 m (east);
  16R/34L = 2500x60 m (west); TRUE BRG 150.24/330.24.
- Computed centre-line spacing from AD2.12 THR coordinates: **211 m**.
- AD2.20 §1.3 RWY relations:
  1) 16L/34R: East-apron departures (in principle) + ALL arrivals (in principle).
  2) 16R/34L: West-apron departures (in principle).
  3) 16L/R preferentially used when tailwind component <= 10 kt (noise).
  4) 16L/R: RNP or LOC approach primarily applied.
  5) 34L/R: visual primarily; RNP/LOC when visual not applicable.
- AD2.20 §1.1 Noise/time: no take-off or landing 1300-2200 UTC
  (= 2200-0700 JST curfew); operating window 07:00-22:00 JST.
- AD2.23 §2: ILS for 16R/34L/16L/34R radiate simultaneously.

## 5. Fukuoka capacity benchmarks (official)

Kyushu Regional Development Bureau, FY Reiwa-1 project-evaluation panel
("福岡空港 滑走路増設事業"):
- Current runway processing capacity: **16.4 万回/yr (~35/hr)**
- After parallel-taxiway doubling: **17.6 万回/yr (38/hr)**
- After 2nd runway: **18.8 万回/yr (40/hr)**, extendable to 21.1 万回/yr.
PI report representative hourly capacity value: **32/hr**.

### 5a. Growth years used in the simulation

Official annual movement forecast (same source): 2025 = **17.7**, 2030 =
**17.8**, 2035 = **18.2** 万回/yr. The present-day schedule is December 2026,
so its annual level is linearly interpolated: 17.7 + 0.1 × 1/5 = **17.72**.

| Year | Movement uplift | Medium-share uplift |
|------|-----------------|---------------------|
| 2026 | 0 (baseline)    | 0                   |
| 2030 | 17.8/17.72 − 1 = +0.45% | +0.28% |
| 2035 | 18.2/17.72 − 1 = +2.71% | +1.71% |

Medium-share uplift = 0.63 × movement uplift (the ratio used in the original
June 2023 study: +5% medium per +8% movements). Both are modelling
assumptions, set in `GROWTH` in `fukuoka_bluesky_sim.py`.

## 6. Primary paper being replicated

Tee, Y. Y. and Zhong, Z. W. (2018). "Modelling and simulation studies of the
runway capacity of Changi Airport." *The Aeronautical Journal*, 122(1253),
1022-1037. doi:10.1017/aer.2018.48
