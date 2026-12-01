"""
Fukuoka runway-capacity study - CHART GENERATOR.

Reads the comparison CSVs produced by fukuoka_bluesky_sim.py --all --all-years
and writes a presentation-ready figure pack (PNG) into output/figures/.

Figures produced:
    fig1_present_day_delays.png   grouped bars: avg dep + arr delay per scenario (2023)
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

YEARS = ["2023", "2030", "2035"]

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
    tag = "" if year == "2023" else f"_{year}"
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
            }
    return rows


def load_all_years():
    return {y: load_year(y) for y in YEARS}


# --------------------------------------------------------------------------
# Figure 1 - present-day scenario comparison (grouped bars)
# --------------------------------------------------------------------------
def fig_present_day(data):
    d = data["2023"]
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
    ax.set_title("Fukuoka present-day (June 2023) average delay by scenario\n"
                 "455 movements, peak 36/hr at 09:00")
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
        if s not in data["2023"]:
            continue
        # average of dep + arr delay as the single "total delay" line
        ys = [(data[y][s]["avg_dep_min"] + data[y][s]["avg_arr_min"]) / 2
              for y in YEARS]
        ax.plot(YEARS, ys, marker=markers[i % len(markers)], linewidth=2,
                label=SHORT[s].replace("\n", " "))
    ax.set_xlabel("Traffic year (official forecast)")
    ax.set_ylabel("Average delay, dep+arr mean (minutes)")
    ax.set_title("Average delay vs forecast traffic growth, by scenario\n"
                 "455 (2023) -> 491 (2030) -> 505 (2035) daily movements")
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
    tag = scenario if year == "2023" else f"{scenario}_{year}"
    path = os.path.join(BASE_DIR, f"results_{tag}.csv")
    if not os.path.isfile(path):
        print(f"  (skip fig4: {path} not found; run with --save)")
        return None
    demand, served = {}, {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            dh = int(r["sched"].split(":")[0])
            ah = int(r["actual"].split(":")[0])
            demand[dh] = demand.get(dh, 0) + 1
            served[ah] = served.get(ah, 0) + 1
    hours = sorted(set(demand) | set(served))
    dvals = [demand.get(h, 0) for h in hours]
    svals = [served.get(h, 0) for h in hours]
    x = range(len(hours))
    w = 0.4

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.bar([i - w / 2 for i in x], dvals, w, label="Scheduled demand",
           color="#8893a8")
    ax.bar([i + w / 2 for i in x], svals, w, label="Served (throughput)",
           color="#2c6fbb")
    ax.axhline(40, ls="--", color="#b4443c", lw=1,
               label="Two-runway benchmark (40/hr)")
    ax.set_xticks(list(x)); ax.set_xticklabels([f"{h:02d}" for h in hours])
    ax.set_xlabel("Hour of day (JST)"); ax.set_ylabel("Movements")
    ax.set_title(f"Hourly demand vs served - {scenario} ({year})")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    out = os.path.join(FIG_DIR, "fig4_hourly_profile.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile-scenario", default="S2A_MIXED_RELAXEDAPRONRULES",
                    help="scenario key for the hourly profile (fig 4)")
    ap.add_argument("--profile-year", default="2035", choices=YEARS,
                    help="year for the hourly profile (fig 4)")
    args = ap.parse_args()

    data = load_all_years()
    print("Writing figures to:", FIG_DIR)
    for fn in (fig_present_day(data), fig_delay_vs_year(data),
               fig_apron_cost(data),
               fig_hourly_profile(args.profile_scenario, args.profile_year)):
        if fn:
            print("  wrote", os.path.basename(fn))
    print("Done.")


if __name__ == "__main__":
    main()
