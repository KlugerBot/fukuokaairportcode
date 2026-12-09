"""
Fukuoka runway-capacity study - CHART GENERATOR.

Reads the comparison CSVs produced by fukuoka_bluesky_sim.py --all --all-years
and writes a presentation-ready figure pack (PNG) into output/figures/.

Figures produced:
    fig1_present_day_delays.png   grouped bars: avg dep + arr delay per scenario (2026)
    fig2_delay_vs_year.png        line chart: avg total delay vs year, per scenario
    fig3_apron_cost.png           the S2A-vs-S2B gap (cost of the apron convention)
    fig4_hourly_profile.png       hourly demand-vs-served for one scenario+year

HOW TO RUN (Windows PowerShell / VSCode), after running the sim at least once:
    pip install matplotlib
    python make_charts.py                       # uses comparison CSVs in the base dir
    python make_charts.py --profile-scenario S2A_MIXED_RELAXEDAPRONRULES --profile-year 2035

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
# Paths: look for the comparison CSVs in the same folder as this script (where
# the sim writes them), mirroring fukuoka_bluesky_sim.py's BASE_DIR logic.
# --------------------------------------------------------------------------
BASE_DIR = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)
if not os.path.isdir(BASE_DIR):
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

FIG_DIR = os.path.join(BASE_DIR, "output", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

YEARS = ["2026", "2030", "2035"]          # 2026 = present day (Dec 2026 timetable)

# Short, legible labels for the x-axis / legend (full keys are long).
SHORT = {
    "S0_SINGLE": "S0\nSINGLE",
    "S1_SEGREGATED": "S1\nSEGREGATED",
    "S2A_MIXED_RELAXEDAPRONRULES": "S2A\nMIXED\n(apron relaxed)",
    "S2B_MIXED_CURRENTAPRONRULES": "S2B\nMIXED\n(apron enforced)",
    "S3_SEMI_MIXED": "S3\nSEMI-MIXED",
    "S4_DEDICATED_MEDIUM": "S4\nDED-MEDIUM",
}
ORDER = list(SHORT)                          # fixed scenario order on every chart


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def comparison_path(year):
    tag = "" if year == YEARS[0] else f"_{year}"
    return os.path.join(BASE_DIR, f"comparison_all_scenarios{tag}.csv")


def load_year(year):
    """Return {scenario: {metric: value}} for one year's comparison CSV."""
    path = comparison_path(year)
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"Missing {path}\nRun:  python fukuoka_bluesky_sim.py --all --all-years"
        )
    rows = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows[r["scenario"]] = {
                "avg_dep_min": int(r["avg_dep_delay_s"]) / 60.0,
                "avg_arr_min": int(r["avg_arr_hold_s"]) / 60.0,
                "total": int(r["total"]),
                "peak_hr": r["peak_demand_hour"],
                "peak_cnt": int(r["peak_demand_count"]),
            }
    return rows


def load_all_years():
    return {y: load_year(y) for y in YEARS}


# --------------------------------------------------------------------------
# Figure 1 - present-day scenario comparison (grouped bars)
# --------------------------------------------------------------------------
def fig_present_day(data):
    d = data[YEARS[0]]
    scen = [s for s in ORDER if s in d]
    dep = [d[s]["avg_dep_min"] for s in scen]
    arr = [d[s]["avg_arr_min"] for s in scen]
    x = range(len(scen))
    w = 0.38

    fig, ax = plt.subplots(figsize=(11, 6))
    b1 = ax.bar([i - w / 2 for i in x], dep, w, label="Avg departure delay",
                color="#2c6fbb")
    b2 = ax.bar([i + w / 2 for i in x], arr, w, label="Avg arrival holding",
                color="#e2862f")
    ax.set_xticks(list(x))
    ax.set_xticklabels([SHORT[s] for s in scen], fontsize=9)
    ax.set_ylabel("Average delay (minutes)")
    any_s = d[scen[0]]
    ax.set_title("Fukuoka present-day (December 2026) average delay by scenario\n"
                 f"{any_s['total']} movements, peak {any_s['peak_cnt']}/hr at {any_s['peak_hr']}")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    for bars in (b1, b2):
        for b in bars:
            ax.annotate(f"{b.get_height():.1f}",
                        (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=8)
    out = os.path.join(FIG_DIR, "fig1_present_day_delays.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 2 - delay vs year (growth story), one line per scenario
# --------------------------------------------------------------------------
def fig_delay_vs_year(data):
    fig, ax = plt.subplots(figsize=(10, 6))
    markers = ["o", "s", "^", "v", "D", "P"]
    for i, s in enumerate(ORDER):
        if s not in data[YEARS[0]]:
            continue
        # average of dep + arr delay as the single "total delay" line
        ys = [(data[y][s]["avg_dep_min"] + data[y][s]["avg_arr_min"]) / 2
              for y in YEARS]
        ax.plot(YEARS, ys, marker=markers[i % len(markers)], linewidth=2,
                label=SHORT[s].replace("\n", " "))
    ax.set_xlabel("Traffic year (official forecast)")
    ax.set_ylabel("Average delay, dep+arr mean (minutes)")
    totals = " -> ".join(f"{data[y][ORDER[0]]['total']} ({y})" for y in YEARS)
    ax.set_title("Average delay vs forecast traffic growth, by scenario\n"
                 f"{totals} daily movements")
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.3)
    out = os.path.join(FIG_DIR, "fig2_delay_vs_year.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 3 - cost of the apron convention (S2B - S2A), avg departure delay
# --------------------------------------------------------------------------
def fig_apron_cost(data):
    a = "S2A_MIXED_RELAXEDAPRONRULES"
    b = "S2B_MIXED_CURRENTAPRONRULES"
    s2a = [data[y][a]["avg_dep_min"] for y in YEARS]
    s2b = [data[y][b]["avg_dep_min"] for y in YEARS]
    cost = [hi - lo for hi, lo in zip(s2b, s2a)]
    x = range(len(YEARS))
    w = 0.38

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.bar([i - w / 2 for i in x], s2a, w, label="S2A - apron relaxed (ceiling)",
           color="#4a9e5c")
    ax.bar([i + w / 2 for i in x], s2b, w, label="S2B - apron enforced (current)",
           color="#b4443c")
    ax.set_xticks(list(x)); ax.set_xticklabels(YEARS)
    ax.set_ylabel("Average departure delay (minutes)")
    ax.set_title("Cost of the apron-side convention (S2B - S2A)\n"
                 "same MIXED operation, two runway-assignment policies")
    for i, c in enumerate(cost):
        top = max(s2a[i], s2b[i])
        ax.annotate(f"+{c:.1f} min", (i, top), ha="center", va="bottom",
                    fontsize=10, fontweight="bold", color="#b4443c")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    out = os.path.join(FIG_DIR, "fig3_apron_cost.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 4 - hourly demand vs served profile (one scenario + year)
# --------------------------------------------------------------------------
def fig_hourly_profile(scenario, year):
    """Read the per-flight results CSV for one run and plot demand vs served."""
    tag = scenario if year == YEARS[0] else f"{scenario}_{year}"
    path = os.path.join(BASE_DIR, f"results_{tag}.csv")
    if not os.path.isfile(path):
        print(f"  (skip fig4: {path} not found; run with --save)")
        return None
    hours, dvals, svals = _hourly_counts(path)
    if hours is None:
        print(f"  (skip fig4: {path} not found; run with --save)")
        return None

    fig, ax = plt.subplots(figsize=(11, 6))
    _draw_hourly(ax, hours, dvals, svals, legend=True)
    ax.set_xlabel("Hour of day (JST)"); ax.set_ylabel("Movements")
    ax.set_title(f"Hourly demand vs served - {scenario} ({year})")
    out = os.path.join(FIG_DIR, "fig4_hourly_profile.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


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


def _draw_hourly(ax, hours, dvals, svals, legend=False):
    """Draw one demand-vs-served hourly bar pair onto a given axis."""
    x = range(len(hours)); w = 0.4
    ax.bar([i - w / 2 for i in x], dvals, w, label="Scheduled demand",
           color="#8893a8")
    ax.bar([i + w / 2 for i in x], svals, w, label="Served (throughput)",
           color="#2c6fbb")
    ax.axhline(40, ls="--", color="#b4443c", lw=1,
               label="Two-runway benchmark (40/hr)")
    ax.set_xticks(list(x)); ax.set_xticklabels([f"{h:02d}" for h in hours], fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    if legend:
        ax.legend()


def _results_path(scenario, year):
    tag = scenario if year == YEARS[0] else f"{scenario}_{year}"
    return os.path.join(BASE_DIR, f"results_{tag}.csv")


def fig_hourly_per_scenario(year):
    """One hourly-profile PNG per scenario for a given year. Returns list."""
    written = []
    for s in ORDER:
        path = _results_path(s, year)
        hours, dvals, svals = _hourly_counts(path)
        if hours is None:
            print(f"  (skip {s} {year}: {os.path.basename(path)} not found; run with --save)")
            continue
        fig, ax = plt.subplots(figsize=(11, 6))
        _draw_hourly(ax, hours, dvals, svals, legend=True)
        ax.set_xlabel("Hour of day (JST)"); ax.set_ylabel("Movements")
        ax.set_title(f"Hourly demand vs served - {s} ({year})")
        out = os.path.join(FIG_DIR, f"fig4_hourly_{s}_{year}.png")
        fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
        written.append(out)
    return written


def fig_hourly_grid(year):
    """One combined 2x3 grid PNG with every scenario's hourly profile (one year)."""
    panels = []
    for s in ORDER:
        hours, dvals, svals = _hourly_counts(_results_path(s, year))
        if hours is not None:
            panels.append((s, hours, dvals, svals))
    if not panels:
        print(f"  (skip grid {year}: no results CSVs found; run with --save)")
        return None

    ncol = 3
    nrow = (len(panels) + ncol - 1) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(5.2 * ncol, 3.4 * nrow),
                             squeeze=False)
    # shared y-limit so panels are visually comparable
    ymax = max(max(max(d), max(sv)) for _, _, d, sv in panels) * 1.08
    for idx, (s, hours, dvals, svals) in enumerate(panels):
        ax = axes[idx // ncol][idx % ncol]
        _draw_hourly(ax, hours, dvals, svals, legend=(idx == 0))
        ax.set_ylim(0, ymax)
        ax.set_title(SHORT[s].replace("\n", " "), fontsize=10)
    # hide any unused panels
    for j in range(len(panels), nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.suptitle(f"Hourly demand vs served - all scenarios ({year})",
                 fontsize=13)
    fig.supxlabel("Hour of day (JST)"); fig.supylabel("Movements")
    out = os.path.join(FIG_DIR, f"fig4_hourly_grid_{year}.png")
    fig.tight_layout(rect=[0, 0, 1, 0.97]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile-scenario", default="S2A_MIXED_RELAXEDAPRONRULES",
                    help="scenario key for the single hourly profile (fig 4)")
    ap.add_argument("--profile-year", default="2035", choices=YEARS,
                    help="year for the single hourly profile (fig 4)")
    ap.add_argument("--hourly-years", nargs="*", default=YEARS, choices=YEARS,
                    help="years to produce per-scenario + grid hourly profiles for "
                         "(default: all three)")
    args = ap.parse_args()

    data = load_all_years()
    print("Writing figures to:", FIG_DIR)
    for fn in (fig_present_day(data), fig_delay_vs_year(data),
               fig_apron_cost(data),
               fig_hourly_profile(args.profile_scenario, args.profile_year)):
        if fn:
            print("  wrote", os.path.basename(fn))

    # Figure 4 family: per-scenario PNGs + one combined grid, per year.
    for yr in args.hourly_years:
        for fn in fig_hourly_per_scenario(yr):
            print("  wrote", os.path.basename(fn))
        grid = fig_hourly_grid(yr)
        if grid:
            print("  wrote", os.path.basename(grid))

    print("Done.")


if __name__ == "__main__":
    main()
