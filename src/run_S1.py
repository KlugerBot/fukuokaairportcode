"""
Phase B test: run ONLY Scenario S1 (SEGREGATED, as-built) end to end.

Steps:
  1. Build movements from the June 2023 timetable (present-day mix).
  2. Run the runway-capacity model under the S1 policy.
  3. Print Changi-style metrics + sanity-check vs the 35/38/40-per-hour benchmark.
  4. Generate the BlueSky .scn scenario for visualisation.
  5. (optional) Fast-forward the scenario headlessly to confirm it is valid.

Run in VSCode:   python src/run_S1.py
Add BlueSky run: python src/run_S1.py --bluesky
"""

import sys
import config as C
from build_movements import build_movements
from runway_model import simulate, sec_to_hhmm
from bluesky_scenario import generate_scn
from paths import out                   # base-dir-aware output path

SCENARIO = "S1_SEGREGATED"
SCN_OUT = out("S1_SEGREGATED.scn")


def fmt_delay(seconds: float) -> str:
    """Human-friendly 'Xs (Ym Zs)' for a delay value."""
    s = int(round(seconds))
    return f"{s}s ({s//60}m{s%60:02d}s)"


def main(run_bluesky: bool = False):
    # 1) movements for the present-day (June 2023) mix
    movements = build_movements(daily_only=True, medium_uplift=0.0)

    # 2) run the capacity model under S1 (two runways, segregated policy)
    res = simulate(movements, SCENARIO, single_runway=False)

    # 3) report
    print("=" * 64)
    print(f"  SCENARIO: {SCENARIO}  (segregated, as-built per AIP AD2.20)")
    print("=" * 64)
    print(f"Total movements   : {res['n_total']}  "
          f"(ARR {res['n_arr']}, DEP {res['n_dep']})")
    print(f"Runway load       : {res['runway_load']}")
    print(f"Avg departure delay : {fmt_delay(res['avg_dep_delay_s'])}")
    print(f"Avg arrival holding : {fmt_delay(res['avg_arr_hold_s'])}")
    print(f"Max departure delay : {fmt_delay(res['max_dep_delay_s'])}")
    print(f"Max arrival holding : {fmt_delay(res['max_arr_hold_s'])}")
    print(f"Peak DEMAND hour  : {res['peak_demand_hour']:02d}:00 "
          f"with {res['peak_demand_count']} scheduled movements")
    print(f"Peak THROUGHPUT hr: {res['peak_hour']:02d}:00 "
          f"with {res['peak_hour_count']} served")

    # demand vs served, hour by hour (demand = offered load; served = after queue)
    print("\nHour | demand | served")
    hours = sorted(set(res["demand_hour"]) | set(res["per_hour"]))
    for hh in hours:
        d = res["demand_hour"].get(hh, 0)
        s = res["per_hour"].get(hh, 0)
        print(f"  {hh:02d}:00 | {d:4d}  | {s:4d}  {'#'*s}")

    # 4) sanity-check against official FUK benchmarks (use peak DEMAND, the
    #    honest offered load, not queue-spillover throughput)
    peak = res["peak_demand_count"]
    print("\nSanity check (peak demand) vs official capacity benchmarks:")
    for label, val in C.BENCHMARK_HR.items():
        verdict = "within" if peak <= val else "ABOVE"
        print(f"  peak demand {peak}/hr vs {label} ({val}/hr): {verdict}")

    # 5) generate the BlueSky scenario file for visualisation / grounding
    generate_scn(movements, SCN_OUT, title=f"FUK {SCENARIO} (June 2023)")
    print(f"\nBlueSky scenario written: {SCN_OUT}")

    # 6) optionally fast-forward it headlessly to confirm validity
    if run_bluesky:
        from bluesky_runner import run_headless
        run_headless(SCN_OUT)       # validity check in the real BlueSky sim


if __name__ == "__main__":
    main(run_bluesky="--bluesky" in sys.argv)
