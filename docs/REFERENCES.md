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
- FUK (June 2023 and December 2026) has no SUPER (A380) and no LIGHT scheduled traffic, so the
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

## 3. Parallel-runway SPACING thresholds (what FUK's 210.6 m allows)

- **Independent parallel approaches** require centre-line spacing **>= 1 035 m
  (3 400 ft)** (reducible under conditions). ICAO Doc 9643 (store.icao.int link
  above); SKYbrary "Simultaneous Approaches to Parallel Runways"
  https://skybrary.aero/articles/simultaneous-approaches-parallel-runways
- **PRM independent close-parallel** operates only for spacing **2 500–4 300 ft
  (762–1 310 m)**. SKYbrary "Precision Runway Monitor (PRM) System"
  https://skybrary.aero/articles/precision-runway-monitor-prm-system
- **Independent SIMULTANEOUS parallel approaches** require centre-line spacing
  **>= 4 300 ft (1 310 m)** (dual runways). FAA AIM 5-4-15 Simultaneous
  (Parallel) Independent ILS/RNAV/GLS Approaches.
- **Dependent parallel approaches, 1.0 NM diagonal** — FAA AIM 5-4-14(c):
  "A minimum of 1.0 NM radar separation (diagonal) ... when runway centerlines
  are at least 2 500 feet but no more than 3 600 feet apart."
- **Dependent parallel approaches, 1.5 NM diagonal (the FUK case)** — FAA AIM
  5-4-14(e): "At certain airports, simultaneous (parallel) DEPENDENT approaches
  are permitted to runways spaced LESS THAN 2500 feet apart. ... the trailing
  aircraft is permitted diagonal separation of NOT LESS THAN 1.5 NM ... all
  aircraft must descend on the glideslope ... when specifically authorized."
  http://www.faraim.org.s3-website-us-east-1.amazonaws.com/faa/aim/378/pdf.txt

### Consequence for FUK
FUK runway spacing = **210.6 m (≈ 691 ft)** (computed from AIP AD2.12 threshold
coordinates; thresholds side-by-side, ~1 m along-track stagger). Two separate
constraints follow:
- **Geometry (AIM 5-4-15):** 210.6 m is far below the 4 300 ft floor, so
  INDEPENDENT simultaneous parallel approaches (Changi scenarios 2d/2e) are
  **not permitted** at FUK and are excluded.
- **But dependent STAGGERED arrivals ARE permitted (AIM 5-4-14(e)):** dual-
  runway arrivals are modelled as a dependent staggered stream with a **1.5 NM
  diagonal** across 16L/16R (an arrival on one runway must be >= 1.5 NM behind
  the last arrival on the other; normal in-trail wake separation applies within
  each runway). This REPLACES the earlier, over-conservative "single serialized
  arrival runway" assumption.
- **Equipment (AIP AD2.12/AD2.23):** 16R/34L currently has **Nil approach
  lighting** (no PALS/TDZ/distance markers), so AS-EQUIPPED it is a
  departures-only runway — exactly the current AIP mode. Scenarios that land
  aircraft on 16R are therefore **"16R-equipped" counterfactuals**: legal under
  AIM 5-4-14 only if 16R is fitted with an approach-aid system in future. They
  quantify the capacity benefit of equipping 16R.

## 4. Fukuoka operational facts

**AIP Japan, RJFF (Fukuoka) AD 2, effective 20 MAR 2025** (file:
"4. FUK Aeronautical Information Publication.pdf", on repo main). Extracts
saved in docs/aip_extract_*.txt.

- AD2.12 Runway physical characteristics: 16L/34R = 2800x60 m (east);
  16R/34L = 2500x60 m (west); TRUE BRG 150.24/330.24.
- Computed centre-line spacing from AD2.12 THR coordinates: **210.6 m (≈ 691 ft)**.
- AD2.12/AD2.23 lighting: **16R/34L has Nil approach lighting** (no PALS/TDZ);
  16L/34R has PALS CAT I. 16R is therefore departures-only as currently equipped.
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

### 5a. Demand cases used in the simulation (2025–2026 sources)

The 2019 Kyushu Regional Development Bureau forecast (18.2 万回/yr in 2035) is
superseded. The simulation now uses:

- **Fukuoka Airport Function Improvement Committee (福岡空港機能向上等検討委員会)**,
  1st meeting 11 Nov 2025 (secretariat: Kyushu Economic Federation and Fukuoka
  International Airport Co.). Its material, as presented to the Fukuoka City
  Council special committee on 28 Jan 2026
  (city.fukuoka.lg.jp/gikaizimukyoku/giji/shisei/documents/260128_toshimondai_sanko2.pdf,
  p.12), gives FY2035 movements of **22.3 万回 (mid case)** and **24.0 万回
  (high case)**. The same slide notes that 24.0 万回 is also the theoretical
  maximum at 45/hr (slots × operating hours × 365).
- The same material (p.7) shows that summer 2025 slot requests were well above
  40/hr in some hours; press coverage of the meeting reports requests above
  60/hr in some time bands (sky-budget.com, 12 Nov 2025).
- The committee asked MLIT to bring forward the **45/hr** capacity in the
  runway-expansion environmental assessment (advanced approach procedures
  with GPS approaches to both runways from the south). MLIT set up the
  **Technical Review Committee on Functional Enhancement of Fukuoka Airport**
  (福岡空港の機能向上に係る技術的検討委員会) on 4 Sep 2026:
  mlit.go.jp/koku/koku_tk5_000201.html; 2nd meeting press release:
  mlit.go.jp/report/press/kouku05_hh_000249.html.
- Current slot limit after the 2nd runway: **40/hr** (Fukuoka City,
  city.fukuoka.lg.jp/kowan/kukotaisaku/shisei/fukuokakuukounokinoukyouka.html).

| Case | Movements/yr | Scale vs present (480/day × 365 = 175,200) |
|------|--------------|---------------------------------------------|
| PRESENT | 175,200 | 1.000 |
| FY2035_MID | 223,000 | 1.273 |
| FY2035_HIGH | 240,000 | 1.370 |

Extra flights are added by stratified sampling (stratum = hour × movement ×
sector, largest-remainder allocation, fixed seed). This keeps each hour's
fleet mix and replaces the earlier "flip the latest Heavies to Medium" rule.

Operating note from the same committee material (p.9): flow direction is about
70% north side / 30% south side. Landings from the north (runway 16) are
straight-in instrument approaches; landings from the south (runway 34) are
visual circling approaches, which the material says make spacing uneven. This
study models runway 16 only.

## 5b. Runway occupancy time (ROT) and aircraft performance

- **Arrival ROT, by RECAT-EU group (log-normal, mean / sd in s):** B 52.5 / 7.0,
  C 55.5 / 4.8, D 44.9 / 6.6, E 44.6 / 6.6, F 45.5 / 6.8. Pérez Maroto, M.,
  Serrano-Mira, L., Ayra, E. S., Pérez-Castán, J. A., Gómez Arnaldo, C. &
  Pérez Sanz, L. (2026), *Aerospace* 13(1), 56, doi:10.3390/aerospace13010056
  (ADS-B, 112,080 arrival pairs, Barcelona RWY 24R, RECAT-EU, 2.5 NM).
  Barcelona applies HIRO procedures, so these values are a lower bound for FUK;
  use `--rot-factor` for sensitivity.
- **ROT sensitivity range (+25%, +50% on the mean):** Sekine, K., Kato, F.,
  Kageyama, K. & Itoh, E. (2021), *Aerospace* 8(6), 165, Table 6 (Haneda 34L).
  The same paper gives the controller spacing buffer used here (IAT sigma
  18 s, "no metering", Table 3, after FAA) and the Japanese limit on
  simultaneous runway occupancy (0.5% of arrivals).
- **Aircraft performance:** EUROCONTROL Aircraft Performance Database
  (contentzone.eurocontrol.int/aircraftperformance), per type: Vat, V2,
  take-off distance, MTOW, wing span, RECAT-EU group. AT46 (ATR 42-600) has no
  page; AT45 values are used (same airframe and MTOM).
- **Departure occupancy** = 2 × take-off distance / V2 (constant acceleration,
  MTOW). This is a derived upper bound, not a measured distribution.

## 5c. Close-parallel coupling and runway crossings

- CSPR (< 2,500 ft) are treated as a single runway for wake separation: FAA
  JO 7110.65 §3-9-6; ICAO Doc 4444 §8.7.3 (parallel runways < 760 m).
- Dependent approaches to CSPR, 1.5 NM diagonal: FAA Order JO 7110.308D (2022),
  faa.gov/documentLibrary/media/Order/2022-02-03_Order_JO_7110.308D_Simultaneos_Dependent_Approches_to_CSPR_FINAL_SIGNED.pdf
- No simultaneous take-off and landing on the two FUK runways: Fukuoka
  committee material (p.9) and press coverage of the MLIT committee (Kyodo,
  Sep 2026).
- 60 s reference interval where no departure wake minimum is defined: ICAO
  APAC eWTS webinar (2023), "ICAO Wake Turbulence Groups" presentation, note
  on the time-based departure minima comparison.
- Runway crossings at close parallels are a recognised eWTS hazard in Japan
  (RJOO arrivals on RWY B crossing RWY A): JCAB, "eWTS Implementation in
  Japan", ICAO APAC eWTS webinar, 27 Jun 2023.
- Readiness jitter (sd 300 s arrivals, 180 s departures) in the Monte Carlo
  runs is a modelling assumption.
- Crossing block time (40 s), taxi penalty (60 s), the 2 NM arrival
  release rule and the 90 s same-runway departure interval are modelling
  assumptions, listed as such in the findings document.

## 6. Primary paper being replicated

Tee, Y. Y. and Zhong, Z. W. (2018). "Modelling and simulation studies of the
runway capacity of Changi Airport." *The Aeronautical Journal*, 122(1253),
1022-1037. doi:10.1017/aer.2018.48

## 7. Tier 2 sources: wake groups, sequencing, stochastic risk

- **ICAO 7-group wake turbulence groups (WTG)**, PANS-ATM (Doc 4444) since
  5 Nov 2020. Group definitions (MTOM, wing span), distance-based arrival
  minima and time-based departure minima: ICAO, "ICAO Wake Turbulence Groups",
  APAC eWTS Webinar, 27 Jun 2023,
  icao.int/sites/default/files/APAC/Meetings/2023/2023%20RECAT%20Webinar/5-Presentations/1.ICAO-Wake-Turbulence-Groups.pdf

  | Leader | Follower: minimum (NM) | Departure (s) |
  |---|---|---|
  | A | B 4, C 5, D 5, E 6, F 6, G 8 | B 100, C 120, D 140, E 160, F 160, G 180 |
  | B | B 3, C 4, D 4, E 5, F 5, G 7 | D 100, E 120, F 120, G 140 |
  | C | D 3, E 3.5, F 3.5, G 6 | D 80, E 100, F 100, G 120 |
  | D | G 4 | G 120 |
  | E | G 4 | G 100 |

  Pairs not listed have no wake minimum (MRS 3 NM on approach).
- **Japan eWTS**: trial from 26 Mar 2020 and operation from 4 Nov 2020 at
  RJTT and RJAA; RJBB/RJOO targeted for end of March 2025. JCAB, "eWTS
  Implementation in Japan", APAC eWTS Webinar 2023; ICAO ATM/SG/10 WP/25 (2022).
- **Type groups used** (from APD MTOM/span): B789, A333 = B; B763 = C;
  B738, A320 = D; E170, CRJ7 = F; AT45/AT46 (MTOM 18,600 kg) = G.
- **Constrained position shifting**: Balakrishnan, H. & Chandran, B. G.
  (2010), *Operations Research* 58(6), 1650–1665. Implemented as a dynamic
  program over positions with a maximum shift k (default 2).
- **Japan go-around criterion** (simultaneous runway occupancy < 0.5% of
  arrivals) and IAT sigma: Sekine et al. (2021), sections 2.2–2.3.

## 8. Tier 3 sources: fuel/CO2 and BlueSky verification

- **OpenAP**: Sun, J., Hoekstra, J. M. & Ellerbroek, J. (2020), *Aerospace*
  7(8), 104, doi:10.3390/aerospace7080104. `FuelFlow.enroute()` for holding,
  `FuelFlow.at_thrust()` at 7% rated thrust for ground delay (ICAO Annex 16
  Vol II LTO idle/taxi setting), `Emission.co2()` = 3.16 kg CO2 per kg fuel.
  Type substitutions: B763 and E170 use OpenAP drag synonyms; CRJ7 -> CRJ9;
  ATR 42 (AT45/AT46) -> E145 because OpenAP has no turboprop model.
- **BlueSky**: Hoekstra, J. M. & Ellerbroek, J. (2016), "BlueSky ATC Simulator
  Project: an Open Data and Open Source Approach", 7th ICRAT. Version 1.1.1.
  Conflict detection: `ASAS ON`, `RESO OFF`, `ZONER 1.45`, `ZONEDH 1000`;
  losses of separation read from `traf.cd.lospairs_all`.
- **Opening-case spacing**: Blumstein, A. (1959), "The Landing Capacity of a
  Runway", *Operations Research* 7(6), 752–763. When the leader is faster, the
  pair is closest where the follower joins the common approach, so the
  threshold gap is s/v_lead + γ(1/v_follow − 1/v_lead). Common approach
  γ = 6 NM is a modelling assumption.
- Holding level/speed/mass (8,000 ft, 210 kt CAS, 75% MTOW) and engines-on
  ground delay are modelling assumptions.
