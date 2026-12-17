"""
Fukuoka runway-capacity study - CHART GENERATOR.

Reads the CSVs produced by
    python fukuoka_bluesky_sim.py --all --all-cases
and writes a presentation-ready figure pack (PNG) into output/figures/.

Two "views" are produced for the delay figures:
  * ALL-DAY   : delays over the whole 07:00-22:00 operating window.
  * PEAK-HOUR : delays for flights SCHEDULED in the present-day peak hour only
                (read from the PRESENT comparison CSV).

Figures produced (ALLDAY + PEAK variants where noted):
    fig1_present_day_delays_{allday,peak}.png   avg dep + arr delay per scenario (PRESENT)
    fig2_delay_vs_demand_{allday,peak}.png      avg delay vs demand case, one line per scenario
    fig3_apron_cost_{allday,peak}.png           S3A-vs-S3B gap (apron convention cost)
    fig4_hourly_<scenario>_<case>.png           hourly demand vs served, per scenario
    fig4_hourly_grid_<case>.png                 all scenarios in one grid
    fig5_saturation_capacity.png                model max hourly throughput vs official values

HOW TO RUN (Windows PowerShell / VSCode), after running the sim:
    pip install matplotlib
    python make_charts.py
"""

import os
import csv
import argparse

import matplotlib
matplotlib.use("Agg")                       # headless-safe (no display needed)
import matplotlib.pyplot as plt

BASE_DIR = (
    r"D:\OneDrive\Ilham Fahreza\0. KOBEUni\1. International Transportation Lab"
    r"\1. Thesis and Research\1. PhD Dissertation\1. Code\Airport Project"
)
if not os.path.isdir(BASE_DIR):
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

FIG_DIR = os.path.join(BASE_DIR, "output", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

CASES = ["PRESENT", "FY2035_MID", "FY2035_HIGH"]
CASE_LABEL = {"PRESENT": "Present\n(Dec 2026, 175k/yr)",
              "FY2035_MID": "FY2035 Mid\n(223k/yr)",
              "FY2035_HIGH": "FY2035 High\n(240k/yr)"}

SHORT = {
    "S0_SINGLE_PRE2025": "S0\nSINGLE\n(pre-2025)",
    "S1_CURRENT_AIP": "S1\nCURRENT AIP\n(semi-mixed)",
    "S2_DEPENDENT_STAGGERED": "S2\nDEPENDENT\nSTAGGERED*",
    "S3A_MIXED_RELAXEDAPRONRULES": "S3A\nMIXED\n(apron relaxed)*",
    "S3B_MIXED_CURRENTAPRONRULES": "S3B\nMIXED\n(apron enforced)*",
    "S4_SEMI_MIXED": "S4\nSEMI-MIXED*",
    "S5_DEDICATED_MEDIUM": "S5\nDED-MEDIUM*",
}
ORDER = list(SHORT)
OFFICIAL = [(35, "35/hr pre-2019"), (38, "38/hr 2019 (dual taxiway)"),
            (40, "40/hr 2025 (current slot limit)"), (45, "45/hr MLIT target")]


# --------------------------------------------------------------------------
# Data loading
# --------------------------------------------------------------------------
def comparison_path(case):
    return os.path.join(BASE_DIR, f"comparison_all_scenarios_{case}.csv")


def results_path(scenario, case):
    return os.path.join(BASE_DIR, f"results_{scenario}_{case}.csv")


def _need(path):
    if not os.path.isfile(path):
        raise FileNotFoundError(
            f"Missing {path}\nRun:  python fukuoka_bluesky_sim.py --all --all-cases")


def load_comparison(case):
    """{scenario: row} from the comparison CSV of one demand case."""
    path = comparison_path(case)
    _need(path)
    with open(path, newline="", encoding="utf-8") as fh:
        return {r["scenario"]: r for r in csv.DictReader(fh)}


def load_case_allday(case):
    rows = {}
    for s, r in load_comparison(case).items():
        rows[s] = {"avg_dep_s": float(r["avg_dep_delay_s"]),
                   "avg_arr_s": float(r["avg_arr_hold_s"]),
                   "total": int(r["total"])}
    return rows


def _present_peak_hour():
    rows = load_comparison(CASES[0])
    return int(next(iter(rows.values()))["peak_demand_hour"].split(":")[0])


PEAK_HOUR = _present_peak_hour()
PEAK_LBL = f"{PEAK_HOUR:02d}:00"


def load_case_peak(case, peak_hour=PEAK_HOUR):
    """PEAK-HOUR avg delays (s), flights SCHEDULED in the peak hour only."""
    rows = {}
    for s in ORDER:
        path = results_path(s, case)
        if not os.path.isfile(path):
            continue
        dep, arr = [], []
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if int(r["sched"].split(":")[0]) != peak_hour:
                    continue
                (dep if r["movement"] == "DEP" else arr).append(float(r["delay_s"]))
        avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
        rows[s] = {"avg_dep_s": avg(dep), "avg_arr_s": avg(arr), "total": len(dep) + len(arr)}
    return rows


def load_all(view):
    loader = load_case_allday if view == "allday" else load_case_peak
    return {c: loader(c) for c in CASES}


# --------------------------------------------------------------------------
# Figure 1 - present-day scenario comparison
# --------------------------------------------------------------------------
def fig_present_day(data, view):
    d = data[CASES[0]]
    scen = [s for s in ORDER if s in d]
    dep = [d[s]["avg_dep_s"] for s in scen]
    arr = [d[s]["avg_arr_s"] for s in scen]
    x = range(len(scen)); w = 0.38
    fig, ax = plt.subplots(figsize=(12, 6.5))
    b1 = ax.bar([i - w / 2 for i in x], dep, w, label="Avg departure delay", color="#2c6fbb")
    b2 = ax.bar([i + w / 2 for i in x], arr, w, label="Avg arrival holding", color="#e2862f")
    ax.set_xticks(list(x)); ax.set_xticklabels([SHORT[s] for s in scen], fontsize=8)
    ax.set_ylabel("Average delay (seconds)")
    scope = ("whole operating day 07:00-22:00" if view == "allday"
             else f"flights scheduled in the peak hour {PEAK_LBL} only")
    ax.set_title("Fukuoka present-day (December 2026) average delay by scenario — "
                 f"{'ALL-DAY' if view == 'allday' else f'PEAK-HOUR ({PEAK_LBL})'}\n"
                 f"{scope}.  * = requires 16R equipped for arrivals")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    for bars in (b1, b2):
        for b in bars:
            ax.annotate(f"{b.get_height():.0f}", (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=7)
    out = os.path.join(FIG_DIR, f"fig1_present_day_delays_{view}.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 2 - delay vs demand case
# --------------------------------------------------------------------------
def fig_delay_vs_demand(data, view):
    fig, ax = plt.subplots(figsize=(11, 6.5))
    markers = ["o", "s", "^", "v", "D", "P", "X"]
    xs = [CASE_LABEL[c] for c in CASES]
    for i, s in enumerate(ORDER):
        if s not in data[CASES[0]]:
            continue
        ys = [(data[c][s]["avg_dep_s"] + data[c][s]["avg_arr_s"]) / 2 for c in CASES]
        ax.plot(xs, ys, marker=markers[i % len(markers)], linewidth=2,
                label=SHORT[s].replace("\n", " "))
    ax.set_xlabel("Demand case (Fukuoka Airport Function Improvement Committee, 2025-26)")
    ax.set_ylabel("Average delay, dep+arr mean (seconds)")
    totals = " -> ".join(f"{TOTALS[c]}" for c in CASES)
    ax.set_title("Average delay vs demand, by scenario — "
                 f"{'ALL-DAY' if view == 'allday' else f'PEAK-HOUR ({PEAK_LBL})'}\n"
                 f"daily movements {totals}")
    ax.legend(fontsize=8, loc="center left", bbox_to_anchor=(1.01, 0.5), title="Scenario")
    ax.grid(alpha=0.3)
    out = os.path.join(FIG_DIR, f"fig2_delay_vs_demand_{view}.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 3 - cost of the apron convention (S3B - S3A)
# --------------------------------------------------------------------------
def fig_apron_cost(data, view):
    a, b = "S3A_MIXED_RELAXEDAPRONRULES", "S3B_MIXED_CURRENTAPRONRULES"
    if a not in data[CASES[0]] or b not in data[CASES[0]]:
        return None
    s3a = [data[c][a]["avg_dep_s"] for c in CASES]
    s3b = [data[c][b]["avg_dep_s"] for c in CASES]
    x = range(len(CASES)); w = 0.38
    fig, ax = plt.subplots(figsize=(10, 6.5))
    ax.bar([i - w / 2 for i in x], s3a, w, label="S3A — apron relaxed (pays runway crossings)",
           color="#4a9e5c")
    ax.bar([i + w / 2 for i in x], s3b, w, label="S3B — apron enforced (no crossings)",
           color="#b4443c")
    ax.set_xticks(list(x)); ax.set_xticklabels([CASE_LABEL[c] for c in CASES])
    ax.set_ylabel("Average departure delay (seconds)")
    ax.set_title("Cost of the apron-side convention (S3B − S3A) — "
                 f"{'ALL-DAY' if view == 'allday' else f'PEAK-HOUR ({PEAK_LBL})'}\n"
                 "same mixed operation, two runway-assignment policies; both require 16R equipped")
    for i in x:
        c = s3b[i] - s3a[i]
        ax.annotate(f"{c:+.0f} s", (i, max(s3a[i], s3b[i])), ha="center", va="bottom",
                    fontsize=10, fontweight="bold", color="#b4443c")
    ax.legend(); ax.grid(axis="y", alpha=0.3)
    out = os.path.join(FIG_DIR, f"fig3_apron_cost_{view}.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 4 - hourly demand vs served
# --------------------------------------------------------------------------
def _hourly_counts(path):
    if not os.path.isfile(path):
        return None, None, None
    demand, served = {}, {}
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            dh = int(r["sched"].split(":")[0]); ah = int(r["actual"].split(":")[0])
            demand[dh] = demand.get(dh, 0) + 1
            served[ah] = served.get(ah, 0) + 1
    hours = sorted(set(demand) | set(served))
    return hours, [demand.get(h, 0) for h in hours], [served.get(h, 0) for h in hours]


def _draw_hourly(ax, hours, dvals, svals):
    x = range(len(hours)); w = 0.4
    ax.bar([i - w / 2 for i in x], dvals, w, color="#8893a8")
    ax.bar([i + w / 2 for i in x], svals, w, color="#2c6fbb")
    ax.axhline(40, ls="--", color="#b4443c", lw=1)
    ax.axhline(45, ls=":", color="#6a3d9a", lw=1)
    if 22 in hours:                                             # curfew hour shaded
        ci = hours.index(22)
        ax.axvspan(ci - 0.5, len(hours) - 0.5, color="#f4cccc", alpha=0.35, zorder=0)
    if PEAK_HOUR in hours:
        pi = hours.index(PEAK_HOUR)
        ax.axvspan(pi - 0.5, pi + 0.5, color="#ffe08a", alpha=0.35, zorder=0)
    ax.set_xticks(list(x)); ax.set_xticklabels([f"{h:02d}" for h in hours], fontsize=8)
    ax.grid(axis="y", alpha=0.3)


def _hourly_legend_handles():
    import matplotlib.patches as mpatches
    from matplotlib.lines import Line2D
    return [
        mpatches.Patch(color="#8893a8", label="Scheduled demand"),
        mpatches.Patch(color="#2c6fbb", label="Served (throughput)"),
        Line2D([0], [0], color="#b4443c", ls="--", lw=1, label="Current slot limit (40/hr)"),
        Line2D([0], [0], color="#6a3d9a", ls=":", lw=1, label="MLIT target (45/hr)"),
        mpatches.Patch(color="#ffe08a", alpha=0.6, label=f"Present peak hour ({PEAK_LBL})"),
        mpatches.Patch(color="#f4cccc", alpha=0.6, label="After 22:00 curfew"),
    ]


def fig_hourly_per_scenario(case):
    written = []
    for s in ORDER:
        hours, dvals, svals = _hourly_counts(results_path(s, case))
        if hours is None:
            continue
        fig, ax = plt.subplots(figsize=(11, 6))
        _draw_hourly(ax, hours, dvals, svals)
        ax.set_xlabel("Hour of day (JST)"); ax.set_ylabel("Movements")
        ax.set_title(f"Hourly demand vs served — {s} ({case})")
        ax.legend(handles=_hourly_legend_handles(), loc="upper left", fontsize=8)
        out = os.path.join(FIG_DIR, f"fig4_hourly_{s}_{case}.png")
        fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
        written.append(out)
    return written


def fig_hourly_grid(case):
    panels = []
    for s in ORDER:
        hours, dvals, svals = _hourly_counts(results_path(s, case))
        if hours is not None:
            panels.append((s, hours, dvals, svals))
    if not panels:
        return None
    ncol = 3; nrow = (len(panels) + ncol - 1) // ncol
    fig, axes = plt.subplots(nrow, ncol, figsize=(5.4 * ncol, 3.5 * nrow), squeeze=False)
    ymax = max(45, max(max(max(d), max(sv)) for _, _, d, sv in panels)) * 1.08
    for idx, (s, hours, dvals, svals) in enumerate(panels):
        ax = axes[idx // ncol][idx % ncol]
        _draw_hourly(ax, hours, dvals, svals)
        ax.set_ylim(0, ymax); ax.set_title(SHORT[s].replace("\n", " "), fontsize=9)
    for j in range(len(panels), nrow * ncol):
        axes[j // ncol][j % ncol].axis("off")
    fig.suptitle(f"Hourly demand vs served — all scenarios ({case})\n"
                 "x-axis: hour of day (JST) · y-axis: movements", fontsize=12)
    fig.supylabel("Movements")
    fig.legend(handles=_hourly_legend_handles(), loc="lower center", ncol=3, fontsize=9,
               frameon=True, bbox_to_anchor=(0.5, 0.005))
    out = os.path.join(FIG_DIR, f"fig4_hourly_grid_{case}.png")
    fig.tight_layout(rect=[0, 0.08, 1, 0.95]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Figure 5 - saturation capacity vs official slot values
# --------------------------------------------------------------------------
def fig_saturation():
    rows = load_comparison(CASES[0])
    scen = [s for s in ORDER if s in rows and rows[s].get("saturation_mvts_hr")]
    if not scen:
        return None
    path = os.path.join(BASE_DIR, f"comparison_study_{CASES[0]}.csv")
    combos = [("legacy", "fcfs")]
    if os.path.isfile(path):                    # all wake x sequencing combinations
        st = {(r["scenario"], r["wake_scheme"], r["sequencing"]): r
              for r in csv.DictReader(open(path, newline="", encoding="utf-8"))}
        combos = [("legacy", "fcfs"), ("legacy", "cps"), ("wtg", "fcfs"), ("wtg", "cps")]
        series = [[float(st[(s, w, q)]["saturation_mvts_hr"]) for s in scen] for w, q in combos]
    else:
        series = [[float(rows[s]["saturation_mvts_hr"]) for s in scen]]
    fig, ax = plt.subplots(figsize=(13, 6.5))
    n = len(series); w = 0.8 / n
    pal = ["#8893a8", "#2c6fbb", "#e2862f", "#4a9e5c"]
    for i, vals in enumerate(series):
        xs = [g + (i - (n - 1) / 2) * w for g in range(len(scen))]
        bars = ax.bar(xs, vals, w, color=pal[i], label=f"{combos[i][0]} wake, {combos[i][1].upper()}")
        for b in bars:
            ax.annotate(f"{b.get_height():.0f}", (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=7)
    colors = ["#999999", "#e2862f", "#b4443c", "#6a3d9a"]
    for (v, lbl), c in zip(OFFICIAL, colors):
        ax.axhline(v, ls="--", lw=1.2, color=c, label=lbl)
    vals = [v for s in series for v in s]
    ax.set_xticks(range(len(scen))); ax.set_xticklabels([SHORT[s] for s in scen], fontsize=8)
    ax.set_ylabel("Movements per hour")
    ax.set_title("Model saturation capacity (present fleet mix, RWY 16, deterministic) vs "
                 "official FUK hourly values\nOfficial values are declared slot limits for "
                 "both runway directions and include planning buffers")
    ax.legend(fontsize=7, loc="upper left", ncol=2); ax.grid(axis="y", alpha=0.3)
    ax.set_ylim(0, max(vals + [45]) * 1.2)
    out = os.path.join(FIG_DIR, "fig5_saturation_capacity.png")
    fig.tight_layout(); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Tier 2 figures - read comparison_study_<case>.csv (python fukuoka_bluesky_sim.py --study ...)
# --------------------------------------------------------------------------
def load_study(case):
    """{(scenario, wake, seq): row} or None if the study file is missing."""
    path = os.path.join(BASE_DIR, f"comparison_study_{case}.csv")
    if not os.path.isfile(path):
        return None
    with open(path, newline="", encoding="utf-8") as fh:
        return {(r["scenario"], r["wake_scheme"], r["sequencing"]): r for r in csv.DictReader(fh)}


def _num(r, k):
    return float(r[k]) if r.get(k) not in (None, "") else float("nan")


def _bars(ax, groups, series, colors, labels, fmt="{:.0f}"):
    """Grouped bars: series = list of value lists (one per series)."""
    n = len(series); w = 0.8 / n
    for i, (vals, c, lbl) in enumerate(zip(series, colors, labels)):
        xs = [g + (i - (n - 1) / 2) * w for g in range(len(groups))]
        bars = ax.bar(xs, vals, w, color=c, label=lbl)
        for b in bars:
            ax.annotate(fmt.format(b.get_height()), (b.get_x() + b.get_width() / 2, b.get_height()),
                        ha="center", va="bottom", fontsize=6)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([SHORT[s] for s in groups], fontsize=7)
    ax.grid(axis="y", alpha=0.3)


def fig_wake_scheme(case="FY2035_HIGH"):
    st = load_study(case)
    if not st:
        return None
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    for ax, key, ttl in ((axes[0], "mc_avg_arr_hold_s", "Average arrival holding (s)"),
                         (axes[1], "mc_avg_dep_delay_s", "Average departure delay (s)")):
        _bars(ax, ORDER, [[_num(st[(s, w, "fcfs")], key) for s in ORDER] for w in ("legacy", "wtg")],
              ["#8893a8", "#2c6fbb"], ["Legacy ICAO (3 classes)", "ICAO WTG / JCAB eWTS (7 groups)"])
        ax.set_title(ttl, fontsize=10)
    axes[0].legend(fontsize=8)
    fig.suptitle(f"Legacy ICAO vs 7-group wake separation (eWTS) — {case}, Monte Carlo means, FCFS")
    out = os.path.join(FIG_DIR, f"fig6_wake_scheme_{case}.png")
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


def fig_cps(case="FY2035_HIGH"):
    st = load_study(case)
    if not st:
        return None
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    for ax, w in zip(axes, ("legacy", "wtg")):
        _bars(ax, ORDER, [[_num(st[(s, w, q)], "mc_avg_arr_hold_s") for s in ORDER]
                          for q in ("fcfs", "cps")],
              ["#e2862f", "#4a9e5c"], ["FCFS", "CPS (dynamic programming)"])
        ax.set_title(f"Average arrival holding (s), {w} wake", fontsize=10)
    axes[0].legend(fontsize=8)
    fig.suptitle(f"Constrained position shifting vs first-come-first-served — {case}, Monte Carlo means")
    out = os.path.join(FIG_DIR, f"fig7_cps_vs_fcfs_{case}.png")
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


def fig_p95():
    studies = {c: load_study(c) for c in CASES}
    if not all(studies.values()):
        return None
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    colors = ["#8893a8", "#2c6fbb", "#b4443c"]
    for ax, key, ttl in ((axes[0], "mc_p95_dep_delay_s", "95th-percentile departure delay (s)"),
                         (axes[1], "mc_p95_arr_hold_s", "95th-percentile arrival holding (s)")):
        _bars(ax, ORDER, [[_num(studies[c][(s, "legacy", "fcfs")], key) for s in ORDER] for c in CASES],
              colors, [CASE_LABEL[c].replace("\n", " ") for c in CASES])
        ax.set_title(ttl, fontsize=10)
    axes[0].legend(fontsize=8)
    fig.suptitle("95th-percentile delay by demand case (Monte Carlo, legacy wake, FCFS)")
    out = os.path.join(FIG_DIR, "fig8_p95_delay.png")
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


def fig_go_around():
    studies = {c: load_study(c) for c in CASES}
    if not all(studies.values()):
        return None
    fig, axes = plt.subplots(1, 2, figsize=(15, 6), sharey=True)
    colors = ["#8893a8", "#2c6fbb", "#b4443c"]
    for ax, w in zip(axes, ("legacy", "wtg")):
        _bars(ax, ORDER, [[100 * _num(studies[c][(s, w, "fcfs")], "go_around_prob") for s in ORDER]
                          for c in CASES],
              colors, [CASE_LABEL[c].replace("\n", " ") for c in CASES], fmt="{:.2f}")
        ax.axhline(0.5, ls="--", color="#b4443c", lw=1.2, label="Japan limit 0.5%")
        ax.set_title(f"ROT-limited go-around probability (%), {w} wake", fontsize=10)
    axes[0].legend(fontsize=8)
    fig.suptitle("Probability that an arrival reaches the threshold before the previous arrival "
                 "has vacated (Monte Carlo, FCFS)")
    out = os.path.join(FIG_DIR, "fig9_go_around_risk.png")
    fig.tight_layout(rect=[0, 0, 1, 0.94]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


def fig_curfew():
    studies = {c: load_study(c) for c in CASES}
    if not all(studies.values()):
        return None
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    colors = ["#8893a8", "#2c6fbb", "#b4443c"]
    _bars(axes[0], ORDER, [[100 * _num(studies[c][(s, "legacy", "fcfs")], "curfew_rwy_prob")
                            for s in ORDER] for c in CASES],
          colors, [CASE_LABEL[c].replace("\n", " ") for c in CASES])
    axes[0].set_title("Days with a runway-induced curfew breach (%)\n(ready before 22:00, served after)",
                      fontsize=10)
    _bars(axes[1], ORDER, [[_num(studies[c][(s, "legacy", "fcfs")], "curfew_rwy_mean")
                            for s in ORDER] for c in CASES],
          colors, [CASE_LABEL[c].replace("\n", " ") for c in CASES], fmt="{:.1f}")
    axes[1].set_title("Runway-induced movements after 22:00 per day (mean)", fontsize=10)
    axes[0].legend(fontsize=8)
    fig.suptitle("22:00 curfew risk (Monte Carlo, legacy wake, FCFS)")
    out = os.path.join(FIG_DIR, "fig10_curfew_risk.png")
    fig.tight_layout(rect=[0, 0, 1, 0.92]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
# Tier 3 figures - fuel/CO2 (OpenAP) and closed-loop BlueSky verification
# --------------------------------------------------------------------------
def fig_co2():
    data = {c: load_comparison(c) for c in CASES}
    if "co2_air_t" not in next(iter(data[CASES[0]].values())):
        return None
    fig, axes = plt.subplots(1, len(CASES), figsize=(17, 6), sharey=True)
    for ax, c in zip(axes, CASES):
        d = data[c]
        air = [float(d[s]["co2_air_t"]) for s in ORDER]
        grd = [float(d[s]["co2_ground_t"]) for s in ORDER]
        x = range(len(ORDER))
        ax.bar(x, air, color="#2c6fbb", label="Airborne holding")
        ax.bar(x, grd, bottom=air, color="#e2862f", label="Ground: queue (engines on) + crossing taxi")
        lo = [float(d[s]["co2_ground_lo_t"]) for s in ORDER] if d[ORDER[0]].get("co2_ground_lo_t") else None
        if lo:
            ax.scatter(list(x), [a + g for a, g in zip(air, lo)], marker="_", s=300, color="black",
                       zorder=3, label="Total if 30% of queue engines-on")
        for i in x:
            ax.annotate(f"{air[i] + grd[i]:.0f}", (i, air[i] + grd[i]), ha="center", va="bottom", fontsize=7)
        ax.set_xticks(list(x)); ax.set_xticklabels([SHORT[s] for s in ORDER], fontsize=6)
        ax.set_title(CASE_LABEL[c].replace("\n", " "), fontsize=10); ax.grid(axis="y", alpha=0.3)
    axes[0].set_ylabel("t CO2 per day from delay")
    axes[0].legend(fontsize=8)
    fig.suptitle("CO2 from runway delay (OpenAP fuel flow; deterministic, legacy wake, FCFS). "
                 "Bars: departure queue engines-on (upper bound); black tick: 30% engines-on")
    out = os.path.join(FIG_DIR, "fig11_delay_co2.png")
    fig.tight_layout(rect=[0, 0, 1, 0.93]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


def fig_bluesky_verification():
    path = os.path.join(BASE_DIR, "bluesky_verification.csv")
    if not os.path.isfile(path):
        return None
    rows = list(csv.DictReader(open(path, newline="", encoding="utf-8")))
    fig, axes = plt.subplots(1, 2, figsize=(15, 6))
    colors = ["#8893a8", "#2c6fbb", "#b4443c"]
    for ax, key, req, ttl in ((axes[0], "bs_min_same_nm", 3.0, "Minimum same-runway distance (NM)"),
                              (axes[1], "bs_min_cross_nm", 1.5, "Minimum cross-runway distance (NM)")):
        series = []
        for c in CASES:
            vals = []
            for s in ORDER:
                r = next((r for r in rows if r["scenario"] == s and r["case"] == c), None)
                v = float(r[key]) if r and r[key] not in ("", "nan") else 0.0
                vals.append(v if v == v else 0.0)
            series.append(vals)
        _bars(ax, ORDER, series, colors, [CASE_LABEL[c].replace("\n", " ") for c in CASES], fmt="{:.2f}")
        ax.axhline(req, ls="--", color="#b4443c", lw=1.2,
                   label=f"{'MRS' if req == 3.0 else 'CSPR diagonal'} {req} NM")
        ax.set_title(ttl, fontsize=10); ax.legend(fontsize=8)
    los = sum(int(r["bs_los_pairs_arr"]) for r in rows)
    inf = sum(int(r["bs_infringements"]) for r in rows)
    fig.suptitle(f"Closed-loop BlueSky check of the optimised schedules (eWTS + CPS): "
                 f"{len(rows)} runs, {los} arrival losses of separation, {inf} infringements\n"
                 "(cross-runway bar at 0 = no cross-runway arrival pairs: S0 and S1 land on 16L only)")
    out = os.path.join(FIG_DIR, "fig12_bluesky_verification.png")
    fig.tight_layout(rect=[0, 0, 1, 0.9]); fig.savefig(out, dpi=200); plt.close(fig)
    return out


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hourly-cases", nargs="*", default=CASES, choices=CASES,
                    help="demand cases to produce hourly profiles for (default: all)")
    args = ap.parse_args()

    print("Writing figures to:", FIG_DIR)
    global TOTALS
    allday = load_all("allday")
    TOTALS = {c: allday[c][ORDER[0]]["total"] for c in CASES}

    for view in ("allday", "peak"):
        data = load_all(view)
        for fn in (fig_present_day(data, view), fig_delay_vs_demand(data, view),
                   fig_apron_cost(data, view)):
            if fn:
                print("  wrote", os.path.basename(fn))
    for case in args.hourly_cases:
        for fn in fig_hourly_per_scenario(case):
            print("  wrote", os.path.basename(fn))
        grid = fig_hourly_grid(case)
        if grid:
            print("  wrote", os.path.basename(grid))
    for fn in (fig_saturation(), fig_wake_scheme(), fig_cps(), fig_p95(),
               fig_go_around(), fig_curfew(), fig_co2(), fig_bluesky_verification()):
        if fn:
            print("  wrote", os.path.basename(fn))
    print("Done.")


if __name__ == "__main__":
    main()
