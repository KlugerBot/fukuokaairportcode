# Fukuoka Airport (RJFF) Runway-Capacity Simulation

A BlueSky-based study of Fukuoka Airport's dual close-parallel runway capacity,
replicating Tee & Zhong (2018) *"Modelling and simulation studies of the runway
capacity of Changi Airport"*.

---

## Full setup from zero (Windows, VSCode PowerShell)

The scripts read `fukuoka_flights.csv` from, and write outputs to, the
`Airport Project` folder when it exists (`BASE_DIR` in the scripts). Clone the
repo inside it:

```powershell
# 0. One time, in an ADMIN PowerShell: allow paths longer than 260 characters
#    (needed because the project path is long and lxml has deep file paths)
New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force

# 1. Get the code
cd "D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
git clone https://github.com/KlugerBot/fukuokaairportcode.git
cd fukuokaairportcode

# 2. Virtual environment + packages
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 3. Put the current flight data where the scripts read it
Copy-Item fukuoka_flights.csv ..\fukuoka_flights.csv -Force

# 4. Simulation, then charts and documents (in this order)
python fukuoka_bluesky_sim.py --study --all-cases --mc 100
python fukuoka_bluesky_sim.py --verify-optimized
python make_charts.py
python src\make_findings_doc.py
python src\make_presentation_doc.py
python src\make_csv.py
python src\make_xlsx.py
```

Outputs land in `Airport Project` (results/comparison CSVs, `.scn` files) and
`Airport Project\output` (figures, Word documents, schedule CSV, Excel).

---

## Quick start — you only need TWO files

To run the simulation on your own laptop, you need just:

```
fukuoka_bluesky_sim.py     <- the simulation
fukuoka_flights.csv        <- the flight data: December 2026 timetable (already in this repo)
```

Put them in the same folder, then:

```bash
pip install bluesky-simulator==1.1.1
python fukuoka_bluesky_sim.py            # scenario S1, prints capacity metrics
python fukuoka_bluesky_sim.py --bluesky  # also runs the headless BlueSky sim
```

That's the whole simulation. Nothing else is required to run it.

### Options

```bash
python fukuoka_bluesky_sim.py --scenario S0_SINGLE_PRE2025           # single-runway baseline
python fukuoka_bluesky_sim.py --scenario S1_CURRENT_AIP              # current AIP (default)
python fukuoka_bluesky_sim.py --scenario S2_DEPENDENT_STAGGERED      # both rwys arrivals, 1.5 NM diagonal *
python fukuoka_bluesky_sim.py --scenario S3A_MIXED_RELAXEDAPRONRULES # mixed, apron rule relaxed *
python fukuoka_bluesky_sim.py --scenario S3B_MIXED_CURRENTAPRONRULES # mixed, apron rule enforced *
python fukuoka_bluesky_sim.py --scenario S4_SEMI_MIXED               # arrivals + overflow *
python fukuoka_bluesky_sim.py --scenario S5_DEDICATED_MEDIUM         # medium-arrival runway *
python fukuoka_bluesky_sim.py --bluesky                      # run headless BlueSky
python fukuoka_bluesky_sim.py --save                         # write results_<scenario>_<case>.csv
python fukuoka_bluesky_sim.py --case FY2035_HIGH             # demand: PRESENT (default), FY2035_MID, FY2035_HIGH
python fukuoka_bluesky_sim.py --all --all-cases              # every scenario, every demand case + comparison CSVs
python fukuoka_bluesky_sim.py --saturation                   # max hourly throughput per scenario vs 35/38/40/45
python fukuoka_bluesky_sim.py --rot-factor 1.25              # ROT sensitivity (+25%)
python fukuoka_bluesky_sim.py --wake wtg                     # ICAO 7-group wake (JCAB eWTS) instead of legacy
python fukuoka_bluesky_sim.py --seq cps --cps-k 2            # constrained position shifting for arrivals
python fukuoka_bluesky_sim.py --mc 100                       # + 100 Monte Carlo replications
python fukuoka_bluesky_sim.py --study --all-cases --mc 100   # full matrix (about 10 min) -> comparison_study_<case>.csv
```

### Fuel, CO2 and BlueSky verification

```bash
pip install openap                                           # fuel/CO2 columns (skipped if missing)
python fukuoka_bluesky_sim.py --scenario S2_DEPENDENT_STAGGERED --case FY2035_HIGH --wake wtg --seq cps --bluesky
python fukuoka_bluesky_sim.py --verify-optimized             # every eWTS+CPS schedule in BlueSky -> bluesky_verification.csv (~15 min)
```

`--bluesky` now runs a closed-loop check: arrivals spawn 6 NM out on final
so they cross the threshold at their sequenced time (flight time measured per
type in BlueSky), BlueSky conflict detection runs with resolution off, and
every arrival pair is checked against its minimum each second. It prints e.g.
`LoS arrival pairs 0 ... infringements 0; threshold-time error mean 0.3 s`.

The study matrix is every scenario × {legacy, wtg} × {fcfs, cps} × demand
case. Monte Carlo adds mean and P95 delay, ROT-limited go-around probability
(Japan limit 0.5%), and 22:00 curfew risk (share of days with a breach, and
arrivals after 22:00, which would have to divert). `make_charts.py` and
`src/make_findings_doc.py` use the study files when they exist.

### Demand cases

| Case | Movements/yr | Source |
|------|--------------|--------|
| PRESENT | ~175,200 (480/day) | December 2026 timetable |
| FY2035_MID | 223,000 | Fukuoka Airport Function Improvement Committee, secretariat mid forecast (2025) |
| FY2035_HIGH | 240,000 | same, high forecast |

Extra flights are drawn by stratified sampling (hour × movement × sector) with
a fixed seed, so runs are reproducible.

### What the model enforces

- Threshold-to-threshold separations, with the leader's runway occupancy time
  (ROT) as a constraint inside the gap, never added on top of it.
- Dependence between 16L and 16R (210.6 m apart) for every pair type:
  1.5 NM arrival diagonal, wake minima behind a Heavy on either runway, a
  60 s departure–departure interval, and no simultaneous landing and take-off.
- Runway crossings: a domestic flight on 16R or an international flight on 16L
  crosses the other runway (40 s block; 60 s extra ground time with no wait,
  crossing included, for arrivals and departures alike, logged as
  `ground_extra_s`; `delay_s` is the runway queue only).
- Arrival priority: departures fill the gaps in the arrival stream.
- Per-type data (`icao_type` column): wake class, approach speed, take-off
  distance and V2 from the EUROCONTROL Aircraft Performance Database; arrival
  ROT distributions from Pérez Maroto et al. (2026).

### Output location

Outputs (`<scenario>_<case>.scn`, `results_<scenario>_<case>.csv` with `--save`,
and `comparison_all_scenarios_<case>.csv` with `--all`) are written to
your base directory, set at the top of `fukuoka_bluesky_sim.py`:

```python
BASE_DIR = r"D:\...\Airport Project"   # your Windows thesis folder
```

If that folder exists it is used automatically; otherwise outputs land next to
the script. The CSV is read from the same base dir, falling back to the folder
beside the script.

---

## Flight data notes

- Daily-operating movements only (480). Cancelled (運休) and date-restricted
  flights are excluded.
- Same-airline flights that alternate by weekday and together run every day
  are merged into one daily movement with a combined callsign, e.g.
  `MM160/MM162`, `SKY502/SKY504/SKY506`. BlueSky uses that callsign as-is.
- The June 2023 data used earlier in the study is in the git history
  (before PR #5).

## Regenerating the flight data (optional)

`fukuoka_flights.csv` is already committed, so you normally never touch this.
If you want to rebuild it from the raw timetable:

```bash
python export_flights_csv.py     # needs src/flight_data.py + src/aircraft_types.py
```

| To rebuild the CSV you need | Why |
|-----------------------------|-----|
| `export_flights_csv.py`     | the exporter |
| `src/flight_data.py`        | the transcribed December 2026 timetable (2026/12/01–31, as of 2026/11/26) |
| `src/aircraft_types.py`     | the fleet-based aircraft-type and wake-category classifier (writes `icao_type`) |

---

## Scenarios

| Name | Changi origin | Runway operation |
|------|---------------|------------------|
| S0_SINGLE_PRE2025 | pre-2025 baseline | one runway, all traffic |
| S1_CURRENT_AIP | 2c-type (as published) | 16L all arrivals + domestic deps; 16R international deps only |
| S2_DEPENDENT_STAGGERED * | dependent parallel | both runways take arrivals, 1.5 NM diagonal stagger; deps by apron side |
| S3A_MIXED_RELAXEDAPRONRULES * | 1b | both runways mixed, any flight on either runway |
| S3B_MIXED_CURRENTAPRONRULES * | 1b | both runways mixed, domestic → 16L, international → 16R |
| S4_SEMI_MIXED * | 2c | arrivals → 16L; 16R = deps + overflow arrivals |
| S5_DEDICATED_MEDIUM * | 2f (dependent) | 16R dedicated to Medium arrivals |

\* = lands aircraft on 16R, which currently has no approach lighting. These are
"16R-equipped" counterfactuals.

Dual-runway arrivals are dependent staggered (FAA AIM 5-4-14(e), 1.5 NM
diagonal across 16L/16R). Independent simultaneous approaches (Changi 2d/2e)
are **excluded**: they need 4,300 ft spacing (AIM 5-4-15); FUK has 210.6 m.
See `docs/REFERENCES.md` for all ICAO/FAA/AIP citations.

---

## What else is in this repo (reference material, not needed to run the sim)

- `docs/` — regulatory references and AIP extracts
- `output/` — pre-built study artefacts (Word document, Excel workbook, CSV)
- `src/` — the earlier modular version of the study and the data/doc generators

The single file `fukuoka_bluesky_sim.py` replaces the whole `src/run_S1.py`
module chain; you do not need any `src/` file to run the simulation.
