# Fukuoka Airport (RJFF) Runway-Capacity Study

A BlueSky-based replication and extension of Tee & Zhong (2018),
*"Modelling and simulation studies of the runway capacity of Changi Airport"*,
applied to **Fukuoka Airport** with its new dual close-parallel runway
configuration (effective 20 March 2025).

See `docs/REFERENCES.md` for all regulatory/technical sources and
`output/Fukuoka_Runway_Capacity_Study.docx` for the full write-up.

## Setup (VSCode)

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Output location (base directory)

All generated files (CSV, XLSX, DOCX, SCN) are written under a base directory
resolved by `src/paths.py`, in this order:

1. The `AIRPORT_PROJECT_DIR` environment variable, if set.
2. The Windows thesis directory hard-coded in `paths.py:BASE_DIR_DEFAULT`
   (`D:\...\Airport Project`), if it exists on disk.
3. Otherwise, the repository root (portable fallback — used on Colab/CI).

Artefacts land in `<base>/output/`. To point it elsewhere without editing code:

```powershell
# Windows PowerShell
$env:AIRPORT_PROJECT_DIR = "D:\path\to\Airport Project"
```
```bash
# macOS/Linux
export AIRPORT_PROJECT_DIR="/path/to/Airport Project"
```

## Run

```bash
cd src

# Build the combined schedule CSV (flight list + hourly movements)
python make_csv.py

# Build the Excel workbook of ALL flights (All/Domestic/International/Hourly sheets)
python make_xlsx.py

# Generate the Word presentation document
python make_presentation_doc.py

# Run scenario S1 (SEGREGATED, as-built) — capacity model + metrics + .scn
python run_S1.py

# Same, and also fast-forward the scenario in a headless BlueSky sim
python run_S1.py --bluesky
```

To watch a scenario in the BlueSky GUI (optional, local only):
`bluesky` then load `output/S1_SEGREGATED.scn`.

## Project layout

```
src/
  config.py              # sourced constants (geometry, wake separation, ROT, benchmarks)
  flight_data.py         # June 2023 FUK timetable (domestic + international)
  aircraft_types.py      # fleet-based wake-category classifier (Medium/Heavy)
  build_movements.py     # timetable -> Movement objects (+ future-growth lever)
  runway_model.py        # capacity sequencer: wake sep, runway policies, metrics
  bluesky_scenario.py    # Movement list -> BlueSky .scn file
  bluesky_runner.py      # deterministic headless .scn executor
  run_S1.py              # Phase B: run scenario S1 end to end
  make_csv.py            # -> output/fukuoka_schedule_june2023.csv
  make_presentation_doc.py  # -> output/Fukuoka_Runway_Capacity_Study.docx
docs/
  REFERENCES.md          # ICAO/FAA/AIP citations, 211 m spacing derivation
  aip_extract_*.txt      # AIP AD2.12 and AD2.20 extracts
output/                  # generated CSV, .docx, .scn
```

## Scenarios

| Name | Changi origin | Runway operation |
|------|---------------|------------------|
| S0_SINGLE            | pre-2025 baseline | one runway, all traffic |
| S1_SEGREGATED        | 1a | arrivals -> 16L; west (intl) deps -> 16R |
| S2_MIXED             | 1b | both runways mixed (experimental) |
| S3_SEMI_MIXED        | 2c | arrivals -> 16L; 16R = deps + overflow arr |
| S4_DEDICATED_MEDIUM  | 2f (dependent) | 16R dedicated to Medium arrivals |

Independent-runway scenarios (Changi 2d/2e) are **excluded**: the 211 m runway
spacing is below the regulatory floor for simultaneous dual-runway arrivals.

Currently implemented and validated: **S1** (Phase B). S0/S2/S3/S4 reuse the
same engine via their runway policies in `runway_model.py` (Phase C).
