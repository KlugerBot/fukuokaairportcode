"""
Fukuoka runway-capacity study - CHART GENERATOR.

Reads the CSVs produced by fukuoka_bluesky_sim.py --all --all-years --save and
writes a presentation-ready figure pack (PNG) into output/figures/.

Two "views" are produced for the delay figures:
  * ALL-DAY   : delays over the whole 07:00-22:00 operating window.
  * PEAK-HOUR : delays for flights SCHEDULED in the peak hour only (the busiest
                present-day demand hour, read from the comparison CSV;
                17:00 for December 2026), to show the busiest slot.

Figures produced (ALLDAY + PEAK variants where noted):
    fig1_present_day_delays_{allday,peak}.png   grouped bars: avg dep + arr delay
                                                per scenario (2026), in SECONDS
    fig2_delay_vs_year_{allday,peak}.png        line chart: avg total delay vs year
    fig3_apron_cost_{allday,peak}.png           S3A-vs-S3B gap (apron convention cost)
    fig4_hourly_<scenario>_<year>.png           per-scenario hourly demand vs served
    fig4_hourly_grid_<year>.png                 all scenarios in one grid (legend OUTSIDE)

HOW TO RUN (Windows PowerShell / VSCode), after running the sim with --save:
    pip install matplotlib
    python make_charts.py                       # uses the CSVs in the base dir

Only dependency beyond the standard library is matplotlib. The simulation
itself needs no third-party packages; this script is separate on purpose.
"""

import os
import csv
import argparse

import matplotlib
matplotlib.use("Agg")                       # headless-safe (no display needed)
import matplotlib.pyplot as plt

# --------------------------------------------------------------------------
# Paths: look for the CSVs in the same folder as this script (where the sim
# writes them), mirroring fukuoka_bluesky_sim.py's BASE_DIR logic.
# --------------------------------------------------------------------------
BASE_DIR = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)
if not os.path.isdir(BASE_DIR):
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

FIG_DIR = os.path.join(BASE_DIR, "output", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

YEARS = ["2026", "2030", "2035"]           # 2026 = present day (Dec 2026 timetable)

# Short, legible labels for the x-axis / titles (full keys are long).
SHORT = {
    "S0_SINGLE_PRE2025": "S0\nSINGLE\n(pre-2025)",
    "S1_CURRENT_AIP": "S1\nCURRENT AIP\n(semi-mixed)",
    "S2_DEPENDENT_STAGGERED": "S2\nDEPENDENT\nSTAGGERED*",
    "S3A_MIXED_RELAXEDAPRONRULES": "S3A\nMIXED\n(apron relaxed)*",
    "S3B_MIXED_CURRENTAPRONRULES": "S3B\nMIXED\n(apron enforced)*",
    "S4_SEMI_MIXED": "S4\nSEMI-MIXED*",
    "S5_DEDICATED_MEDIUM": "S5\nDED-MEDIUM*",
}
ORDER = list(SHORT)                          # fixed scenario order on every chart
# Scenarios needing 16R equipped (marked with * in labels).
REQUIRES_16R = {
    "S2_DEPENDENT_STAGGERED", "S3A_MIXED_RELAXEDAPRONRULES",
    "S3B_MIXED_CURRENTAPRONRULES", "S4_SEMI_MIXED", "S5_DEDICATED_MEDIUM",
}


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def comparison_path(year):
    tag = "" if year == YEARS[0] else f"_{year}"
    return os.path.join(BASE_DIR, f"comparison_all_scenarios{tag}.csv")


def results_path(scenario, year):
    tag = scenario if year == YEARS[0] else f"{scenario}_{year}"
    return os.path.join(BASE_DIR, f"results_{tag}.csv")


def load_year_allday(year):
    """ALL-DAY avg delays (seconds) per scenario, from the comparison CSV."""
    path = comparison_path(year)
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"Missing {path}\nRun:  python fukuoka_bluesky_sim.py --all --all-years --save"
        )
    rows = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows[r["scenario"]] = {
                "avg_dep_s": float(r["avg_dep_delay_s"]),
                "avg_arr_s": float(r["avg_arr_hold_s"]),
                "total": int(r["total"]),
            }
    return rows


def _present_peak_hour():
    """Busiest present-day demand hour (int), from the comparison CSV."""
    path = comparison_path(YEARS[0])
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"Missing {path}\nRun:  python fukuoka_bluesky_sim.py --all --all-years --save"
        )
    with open(path, newline="", encoding="utf-8") as fh:
        return int(next(csv.DictReader(fh))["peak_demand_hour"].split(":")[0])


PEAK_HOUR = _present_peak_hour()             # 17 for December 2026
PEAK_LBL = f"{PEAK_HOUR:02d}:00"


def load_year_peak(year, peak_hour=PEAK_HOUR):
    """PEAK-HOUR avg delays (seconds) per scenario, from per-flight results CSVs.
    Only flights SCHEDULED in the peak hour are counted."""
    rows = {}
    for s in ORDER:
        path = results_path(s, year)
        if not os.path.isfile(path):
            continue
        dep, arr = [], []
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if int(r["sched"].split(":")[0]) != peak_hour:
                    continue
                (dep if r["movement"] == "DEP" else arr).append(float(r["delay_s"]))
        avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
        rows[s] = {"avg_dep_s": avg(dep), "avg_arr_s": avg(arr),
                   "total": len(dep) + len(arr)}
    return rows


def load_all(view):
    """view = 'allday' or 'peak'. Returns {year: {scenario: {...seconds...}}}."""
    loader = load_year_allday if view == "allday" else load_year_peak
    return {y: loader(y) for y in YEARS}


# --------------------------------------------------------------------------
# Figure 1 - present-day scenario comparison (grouped bars, SECONDS)
# --------------------------------------------------------------------------
def fig_present_day(data, view):
    d = data[YEARS[0]]
    scen = [s for s in ORDER if s in d]
    dep = [d[s]["avg_dep_s"] for s in scen]
    arr = [d[s]["avg_arr_s"] for s in scen]
    x = range(len(scen))
    w = 0.38

    fig, ax = plt.subplots(figsize=(12, 6.5))
    b1 = ax.bar([i - w / 2 for i in x], dep, w, label="Avg departure delay",
                color="#2c6fbb")
    b2 = ax.bar([i + w / 2 for i in x], arr, w, label="Avg arrival holding",
                color="#e2862f")
    ax.set_xticks(list(x))
    ax.set_xticklabels([SHORT[s] for s in scen], fontsize=8)
    ax.set_ylabel("Average delay (seconds)")
    scope = ("whole operating day 07:00-22:00" if view == "allday"
             else f"flights scheduled in the peak hour {PEAK_LBL} only")
    ax.set_title("Fukuoka present-day (December 2026) average delay by scenario — "
                 f"{'ALL-DAY' if view == 'allday' else f'PEAK-HOUR ({PEAK_LBL})'}\n"
                 f"{scope}.  * = requires 16R equipped for arrivals")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    for bars in (b1, b2):
        for b in bars:
            ax.annotate(f"{b.get_height():.0f}",
                        (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=7)
    out = os.path.join(FIG_DIR, f"fig1_present_day_delays_{view}.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 2 - delay vs year (growth story), one line per scenario (SECONDS)
# --------------------------------------------------------------------------
def fig_delay_vs_year(data, view):
    fig, ax = plt.subplots(figsize=(11, 6.5))
    markers = ["o", "s", "^", "v", "D", "P", "X"]
    for i, s in enumerate(ORDER):
        if s not in data[YEARS[0]]:
            continue
        ys = [(data[y][s]["avg_dep_s"] + data[y][s]["avg_arr_s"]) / 2 for y in YEARS]
        ax.plot(YEARS, ys, marker=markers[i % len(markers)], linewidth=2,
                label=SHORT[s].replace("\n", " "))
    ax.set_xlabel("Traffic year (official forecast)")
    ax.set_ylabel("Average delay, dep+arr mean (seconds)")
    scope = "whole day" if view == "allday" else f"peak hour {PEAK_LBL} only"
    totals = " -> ".join(f"{TOTALS[y]} ({y})" for y in YEARS)
    ax.set_title("Average delay vs forecast traffic growth, by scenario — "
                 f"{'ALL-DAY' if view == 'allday' else f'PEAK-HOUR ({PEAK_LBL})'}\n"
                 f"{scope};  {totals} daily movements")
    # legend outside, to the right, so it never covers a line
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.01, 0.5),
              frameon=True, title="Scenario")
    ax.grid(alpha=0.3)
    out = os.path.join(FIG_DIR, f"fig2_delay_vs_year_{view}.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 3 - cost of the apron convention (S3B - S3A), avg dep delay (SECONDS)
# --------------------------------------------------------------------------
def fig_apron_cost(data, view):
    a = "S3A_MIXED_RELAXEDAPRONRULES"
    b = "S3B_MIXED_CURRENTAPRONRULES"
    if a not in data[YEARS[0]] or b not in data[YEARS[0]]:
        print(f"  (skip fig3 {view}: S3A/S3B not found)")
        return None
    s3a = [data[y][a]["avg_dep_s"] for y in YEARS]
    s3b = [data[y][b]["avg_dep_s"] for y in YEARS]
    cost = [hi - lo for hi, lo in zip(s3b, s3a)]
    x = range(len(YEARS))
    w = 0.38

    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.bar([i - w / 2 for i in x], s3a, w, label="S3A — apron relaxed (ceiling)",
           color="#4a9e5c")
    ax.bar([i + w / 2 for i in x], s3b, w, label="S3B — apron enforced",
           color="#b4443c")
    ax.set_xticks(list(x)); ax.set_xticklabels(YEARS)
    ax.set_ylabel("Average departure delay (seconds)")
    scope = "whole day" if view == "allday" else f"peak hour {PEAK_LBL} only"
    ax.set_title("Cost of the apron-side convention (S3B − S3A) — "
                 f"{'ALL-DAY' if view == 'allday' else f'PEAK-HOUR ({PEAK_LBL})'}\n"
                 f"same MIXED operation, two runway-assignment policies ({scope}); "
                 "both require 16R equipped")
    for i, c in enumerate(cost):
        top = max(s3a[i], s3b[i])
        ax.annotate(f"+{c:.0f} s", (i, top), ha="center", va="bottom",
                    fontsize=10, fontweight="bold", color="#b4443c")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    out = os.path.join(FIG_DIR, f"fig3_apron_cost_{view}.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 4 - hourly demand vs served profile
# --------------------------------------------------------------------------
def _hourly_counts(path):
    """Return (hours, demand_vals, served_vals) from a per-flight results CSV,
    or (None, None, None) if the file is missing."""
    if not os.path.isfile(path):
        return None, None, None
    demand, served = {}, {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            dh = int(r["sched"].split(":")[0])
            ah = int(r["actual"].split(":")[0])
            demand[dh] = demand.get(dh, 0) + 1
            served[ah] = served.get(ah, 0) + 1
    hours = sorted(set(demand) | set(served))
    return hours, [demand.get(h, 0) for h in hours], [served.get(h, 0) for h in hours]


def _draw_hourly(ax, hours, dvals, svals, highlight_peak=True):
    """Draw one demand-vs-served hourly bar pair onto a given axis. No legend
    here -- the legend is added once, outside, by the caller."""
    x = range(len(hours)); w = 0.4
    ax.bar([i - w / 2 for i in x], dvals, w, color="#8893a8")        # scheduled demand
    ax.bar([i + w / 2 for i in x], svals, w, color="#2c6fbb")        # served
    ax.axhline(40, ls="--", color="#b4443c", lw=1)                   # 40/hr benchmark
    if highlight_peak and PEAK_HOUR in hours:
        pi = hours.index(PEAK_HOUR)
        ax.axvspan(pi - 0.5, pi + 0.5, color="#ffe08a", alpha=0.35, zorder=0)
    ax.set_xticks(list(x)); ax.set_xticklabels([f"{h:02d}" for h in hours], fontsize=8)
    ax.grid(axis="y", alpha=0.3)


# shared legend handles for the hourly figures
def _hourly_legend_handles():
    import matplotlib.patches as mpatches
    from matplotlib.lines import Line2D
    return [
        mpatches.Patch(color="#8893a8", label="Scheduled demand"),
        mpatches.Patch(color="#2c6fbb", label="Served (throughput)"),
        Line2D([0], [0], color="#b4443c", ls="--", lw=1,
               label="Two-runway benchmark (40/hr)"),
        mpatches.Patch(color="#ffe08a", alpha=0.6, label=f"Peak hour ({PEAK_LBL})"),
    ]


def fig_hourly_per_scenario(year):
    """One hourly-profile PNG per scenario for a given year. Returns list."""
    written = []
    for s in ORDER:
        hours, dvals, svals = _hourly_counts(results_path(s, year))
        if hours is None:
            print(f"  (skip {s} {year}: results CSV not found; run with --save)")
            continue
        fig, ax = plt.subplots(figsize=(11, 6))
        _draw_hourly(ax, hours, dvals, svals)
        ax.set_xlabel("Hour of day (JST)"); ax.set_ylabel("Movements")
        ax.set_title(f"Hourly demand vs served — {s} ({year})")
        ax.legend(handles=_hourly_legend_handles(), loc="upper left", fontsize=8)
        out = os.path.join(FIG_DIR, f"fig4_hourly_{s}_{year}.png")
        fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
        written.append(out)
    return written


def fig_hourly_grid(year):
    """Combined grid PNG with every scenario's hourly profile (one year).
    The legend is placed OUTSIDE the panels (below the grid) so it never
    covers the first scenario."""
    panels = []
    for s in ORDER:
        hours, dvals, svals = _hourly_counts(results_path(s, year))
        if hours is not None:
            panels.append((s, hours, dvals, svals))
    if not panels:
        print(f"  (skip grid {year}: no results CSVs found; run with --save)")
        return None

    ncol = 3
    nrow = (len(panels) + ncol - 1) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(5.4 * ncol, 3.5 * nrow),
                             squeeze=False)
    # include the 40/hr benchmark so its line is never clipped off the top
    ymax = max(40, max(max(max(d), max(sv)) for _, _, d, sv in panels)) * 1.08
    for idx, (s, hours, dvals, svals) in enumerate(panels):
        ax = axes[idx // ncol][idx % ncol]
        _draw_hourly(ax, hours, dvals, svals)
        ax.set_ylim(0, ymax)
        ax.set_title(SHORT[s].replace("\n", " "), fontsize=9)
    for j in range(len(panels), nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.suptitle(f"Hourly demand vs served — all scenarios ({year})\n"
                 "x-axis: hour of day (JST) · y-axis: movements", fontsize=12)
    fig.supylabel("Movements")
    # legend OUTSIDE the panels, centred below the whole grid
    fig.legend(handles=_hourly_legend_handles(), loc="lower center",
               ncol=4, fontsize=9, frameon=True, bbox_to_anchor=(0.5, 0.005))
    out = os.path.join(FIG_DIR, f"fig4_hourly_grid_{year}.png")
    # leave room at the bottom for the legend and top for the two-line suptitle
    fig.tight_layout(rect=[0, 0.06, 1, 0.95]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hourly-years", nargs="*", default=YEARS, choices=YEARS,
                    help="years to produce per-scenario + grid hourly profiles for "
                         "(default: all three)")
    args = ap.parse_args()

    print("Writing figures to:", FIG_DIR)
    global TOTALS
    allday = load_all("allday")
    TOTALS = {y: allday[y][ORDER[0]]["total"] for y in YEARS}   # daily movements per year

    # Delay figures: both ALL-DAY and PEAK-HOUR views.
    for view in ("allday", "peak"):
        data = load_all(view)
        for fn in (fig_present_day(data, view),
                   fig_delay_vs_year(data, view),
                   fig_apron_cost(data, view)):
            if fn:
                print("  wrote", os.path.basename(fn))

    # Hourly profiles: per-scenario PNGs + one combined grid (legend outside).
    for yr in args.hourly_years:
        for fn in fig_hourly_per_scenario(yr):
            print("  wrote", os.path.basename(fn))
        grid = fig_hourly_grid(yr)
        if grid:
            print("  wrote", os.path.basename(grid))

    print("Done.")


if __name__ == "__main__":
    main()
