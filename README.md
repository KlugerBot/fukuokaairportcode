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
python fukuoka_bluesky_sim.py --all --all-years
python make_charts.py
python src\make_findings_doc.py
python src\make_presentation_doc.py
python src\make_csv.py
python src\make_xlsx.py
```

Outputs land in `Airport Project` (results/comparison CSVs, `.scn` files) and
`Airport Project\output` (figures, Word documents, schedule CSV, Excel).

---

## BlueSky scenario files (.scn)

Every simulation run writes one native BlueSky `.scn` per scenario and year to
`Airport Project` (`<scenario>.scn` for 2026, `<scenario>_<year>.scn` for
2030/2035). Each flight gets a `CRE` and a `DEL`:

- arrivals spawn 15 NM out on final 290 s before their sequenced landing time
  and are deleted on touchdown;
- departures spawn at the threshold at their take-off time and are deleted
  5 minutes later (about 19 NM out, 6,400 ft).

So BlueSky's traffic count shows only aircraft actually in the air near FUK.

**Headless** (no GUI):

```powershell
python fukuoka_bluesky_sim.py --scenario S2_DEPENDENT_STAGGERED --bluesky
python fukuoka_bluesky_sim.py --all --all-years --bluesky
```

Each run prints e.g. `[BlueSky] injected 1680 commands; peak concurrent aircraft 7; remaining at end 0`.

**GUI** (watch it fly):

```powershell
python -m pip install "bluesky-simulator[full]==1.1.1"
New-Item -ItemType Directory -Force ..\bluesky\scenario | Out-Null
Copy-Item ..\S2_DEPENDENT_STAGGERED.scn ..\bluesky\scenario\ -Force
bluesky --workdir ..\bluesky
```

Then in the BlueSky console: `IC S2_DEPENDENT_STAGGERED`, `PAN RJFF`,
`FF 25200` (skip to 07:00), and optionally `DTMULT 10` to speed up.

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
python fukuoka_bluesky_sim.py --save                         # write results_<scenario>.csv
python fukuoka_bluesky_sim.py --year 2035                    # growth year: 2026 (default), 2030, 2035
python fukuoka_bluesky_sim.py --all --all-years              # every scenario, every year + comparison CSVs
```

### Output location

Outputs (`.scn` scenario file, and `results_*.csv` with `--save`) are written to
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
| `src/aircraft_types.py`     | the fleet-based wake-category classifier |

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
