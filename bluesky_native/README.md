# FUK native BlueSky simulation (side experiment)

A small, self-contained experiment that runs the Fukuoka (RJFF) June 2023
timetable as a **real BlueSky simulation** — BlueSky's own flight model flies
every aircraft.

This is **separate from the capacity study**. It does no sequencing or wake
separation; it just spawns each scheduled flight and lets BlueSky fly it. The
capacity numbers in the main project come from the custom model, not from here.

## Files

| File | What it does |
|------|--------------|
| `fuk_bluesky_scn.py` | Reads `../fukuoka_flights.csv`, writes a native BlueSky `.scn` (`CRE`/`DEST`/`SPD`/`ALT`) |
| `fuk_bluesky_run.py` | Loads the `.scn` and replays it headlessly in BlueSky, prints traffic stats |
| `fuk_june2023.scn` | Generated scenario (455 flights, 07:00–22:00 JST) |

## Run it in VSCode

```bash
pip install "bluesky-simulator[full]"

# 1. (re)build the scenario from the CSV
python fuk_bluesky_scn.py

# 2a. open it in the BlueSky GUI and watch it:
#     start BlueSky, then in its console:  IC fuk_june2023.scn
#
# 2b. or replay it headlessly and print stats:
python fuk_bluesky_run.py
python fuk_bluesky_run.py --step 10        # coarser steps = faster
```

## Notes

- Aircraft types are a simple wake-category proxy: Heavy → `B77W`, else `B738`.
- Arrivals spawn 12 NM out on final to runway 16; departures spawn at the
  threshold and climb out. Flights alternate 16L/16R only so both runways are
  visibly used — this is cosmetic, not a capacity decision.
- The headless runner injects timed commands onto the stack itself instead of
  using BlueSky's `IC` loader, which doesn't fire reliably in a detached loop.
- BlueSky needs a writable working dir under `$HOME` (it creates `~/bluesky` on
  first run). That's fine on a normal machine; it only fails on a read-only
  filesystem.
