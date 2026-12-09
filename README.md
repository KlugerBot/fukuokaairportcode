# Fukuoka Airport (RJFF) Runway-Capacity Simulation

A BlueSky-based study of Fukuoka Airport's dual close-parallel runway capacity,
replicating Tee & Zhong (2018) *"Modelling and simulation studies of the runway
capacity of Changi Airport"*.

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
