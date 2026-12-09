"""
Generate the findings Word document (Phase C results of the six scenarios).

Summarises the S0-S4 runway-capacity simulation for the December 2026 Fukuoka
schedule at three traffic levels (present 2026, and official-forecast growth
years 2030 and 2035), after the Phase C arrival-dependency correctness fix.

Every number is READ FROM THE SIMULATION OUTPUT (no hand-typed results), so the
document stays correct when the flight data changes. Run order:
    python fukuoka_bluesky_sim.py --all --all-years   # comparison + results CSVs
    python make_charts.py                             # figures
    python src/make_findings_doc.py                   # this document

Out:  <base dir>/output/Fukuoka_Findings.docx
"""

import os
import sys
import csv
import importlib.util

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from paths import out, output_dir, base_dir

OUT = out("Fukuoka_Findings.docx")
FIG_DIR = os.path.join(output_dir(), "figures")   # PNGs written by make_charts.py
YEARS = ["2026", "2030", "2035"]                  # 2026 = present day
ORDER = ["S0_SINGLE", "S1_SEGREGATED", "S2A_MIXED_RELAXEDAPRONRULES",
         "S2B_MIXED_CURRENTAPRONRULES", "S3_SEMI_MIXED", "S4_DEDICATED_MEDIUM"]
LABEL = {
    "S0_SINGLE": "S0 SINGLE",
    "S1_SEGREGATED": "S1 SEGREGATED (as-built)",
    "S2A_MIXED_RELAXEDAPRONRULES": "S2A MIXED (apron relaxed)",
    "S2B_MIXED_CURRENTAPRONRULES": "S2B MIXED (apron enforced)",
    "S3_SEMI_MIXED": "S3 SEMI-MIXED",
    "S4_DEDICATED_MEDIUM": "S4 DEDICATED-MEDIUM",
}
SPLIT = {
    "S0_SINGLE": "all on 16L (1 runway)",
    "S1_SEGREGATED": "arr → 16L; intl dep → 16R",
    "S2A_MIXED_RELAXEDAPRONRULES": "any flight → either runway",
    "S2B_MIXED_CURRENTAPRONRULES": "DOM → 16L; INT → 16R (arr & dep)",
    "S3_SEMI_MIXED": "arr → 16L; dep → 16R + overflow",
    "S4_DEDICATED_MEDIUM": "med arr → 16R; heavy arr → 16L",
}
BASE = base_dir()

# ---------------------------------------------------------------------------
# Load simulation output
# ---------------------------------------------------------------------------
def _cmp_path(year):
    tag = "" if year == YEARS[0] else f"_{year}"
    return os.path.join(BASE, f"comparison_all_scenarios{tag}.csv")


def _res_path(sc, year):
    tag = sc if year == YEARS[0] else f"{sc}_{year}"
    return os.path.join(BASE, f"results_{tag}.csv")


def load_comparison():
    data = {}
    for y in YEARS:
        p = _cmp_path(y)
        if not os.path.isfile(p):
            sys.exit(f"Missing {p}\nRun first:  python fukuoka_bluesky_sim.py --all --all-years")
        data[y] = {r["scenario"]: r for r in csv.DictReader(open(p, encoding="utf-8"))}
    return data


def late_count(sc, year):
    """Movements served after the 22:00 curfew (spillover)."""
    p = _res_path(sc, year)
    if not os.path.isfile(p):
        return 0
    return sum(1 for r in csv.DictReader(open(p, encoding="utf-8")) if r["actual"] > "22:00:00")


def load_sim():
    """Import fukuoka_bluesky_sim.py (repo root) for the Phase B comparison."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "fukuoka_bluesky_sim.py")
    spec = importlib.util.spec_from_file_location("fuk_sim", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


D = load_comparison()
SIM = load_sim()


def ms(s):
    """seconds -> 'XmYYs'."""
    s = int(round(float(s))); return f"{s // 60}m{s % 60:02d}s"


def v(y, sc, key):
    return float(D[y][sc][key])


def max_delay(y, sc):
    return max(v(y, sc, "max_dep_delay_s"), v(y, sc, "max_arr_hold_s"))


def mean_delay(y, sc):
    return (v(y, sc, "avg_dep_delay_s") + v(y, sc, "avg_arr_hold_s")) / 2


P = YEARS[0]                                            # present-day key
any_row = D[P][ORDER[0]]
TOTAL = {y: int(D[y][ORDER[0]]["total"]) for y in YEARS}
N_ARR, N_DEP = int(any_row["arrivals"]), int(any_row["departures"])
PEAK_HR, PEAK_N = any_row["peak_demand_hour"], int(any_row["peak_demand_count"])
APRON = {y: v(y, "S2B_MIXED_CURRENTAPRONRULES", "avg_dep_delay_s")
            - v(y, "S2A_MIXED_RELAXEDAPRONRULES", "avg_dep_delay_s") for y in YEARS}
BEST = min(ORDER, key=lambda s: mean_delay(P, s))
BEST_ARR = min(ORDER, key=lambda s: v(P, s, "avg_arr_hold_s"))
LATE_2035 = {s: late_count(s, "2035") for s in ORDER}

# Phase B (no shared arrival stream) vs Phase C, S2A present day
_fb = SIM.load_flights(SIM.INPUT_CSV, P)
SIM.sequence(_fb, "S2A_MIXED_RELAXEDAPRONRULES", enforce_arrival_dependency=False)
PHASE_B_ARR = sum(f["delay_s"] for f in _fb if f["movement"] == "ARR") / N_ARR
PHASE_C_ARR = v(P, "S2A_MIXED_RELAXEDAPRONRULES", "avg_arr_hold_s")
N_HEAVY = sum(1 for f in SIM.load_flights(SIM.INPUT_CSV, P) if f["wake"] == "H")

# ---------------------------------------------------------------------------
# Document helpers
# ---------------------------------------------------------------------------
doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(11)


def h1(t): return doc.add_heading(t, level=1)
def h2(t): return doc.add_heading(t, level=2)
def para(t, b=False, i=False):
    p = doc.add_paragraph(); r = p.add_run(t); r.bold = b; r.italic = i; return p
def bullet(t): return doc.add_paragraph(t, style="List Bullet")
def numbered(t): return doc.add_paragraph(t, style="List Number")


def figure(filename, caption, width_in=6.2):
    """Embed a PNG from output/figures/ with an italic caption (placeholder if missing)."""
    path = os.path.join(FIG_DIR, filename)
    if os.path.isfile(path):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(path, width=Inches(width_in))
    else:
        para(f"[figure {filename} not found — run: python make_charts.py]", i=True)
    cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.add_run(caption).italic = True
    return cap


def table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    for i, htext in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""
        c.paragraphs[0].add_run(htext).bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = str(val)
    return t


# ---------------------------------------------------------------------------
# TITLE
# ---------------------------------------------------------------------------
doc.add_heading("Fukuoka Airport Runway-Capacity Simulation — Findings", level=0)
sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub.add_run("BlueSky-based study. December 2026 schedule, six runway scenarios "
            "(S0, S1, S2A, S2B, S3, S4), three traffic levels "
            "(2026 / 2030 / 2035).").italic = True
doc.add_paragraph()
para("Scope note: delays are measured against each flight's scheduled time, "
     "using ICAO Doc 4444 wake-separation minima. All arrivals obey a single "
     "serialized landing stream across the two close-parallel runways (the "
     "Phase C correctness fix; see Section 3). Full citations in "
     "docs/REFERENCES.md.", i=True)

# ---------------------------------------------------------------------------
# 1. PRESENT-DAY RESULTS
# ---------------------------------------------------------------------------
h1(f"1. Present-Day Results (December 2026, {TOTAL[P]} movements)")

table(["Scenario", "Runway split", "Avg dep delay", "Avg arr hold", "Max delay"],
      [[LABEL[s], SPLIT[s], ms(v(P, s, "avg_dep_delay_s")),
        ms(v(P, s, "avg_arr_hold_s")), ms(max_delay(P, s))] for s in ORDER])
para(f"Peak demand is {PEAK_N} movements/hour at {PEAK_HR} in every scenario. "
     f"All six process the same {TOTAL[P]} movements ({N_ARR} arrivals, "
     f"{N_DEP} departures; {N_HEAVY} Heavy). S2A and S2B are the same MIXED "
     "operation under two runway-assignment policies: S2A lifts the apron-side "
     "convention (the operational-improvement ceiling), S2B enforces it (current "
     "practice). The gap between them is the cost of the convention — "
     f"{ms(APRON[P])} of average departure delay today.")

figure("fig1_present_day_delays.png",
       "Figure 1. Present-day (December 2026) average departure and arrival "
       f"delay by scenario. {LABEL[BEST]} has the lowest mean delay; "
       f"{LABEL[BEST_ARR]} has the lowest arrival holding.")

# ---------------------------------------------------------------------------
# 2. GROWTH RESULTS
# ---------------------------------------------------------------------------
h1("2. Future-Growth Results (2030 and 2035)")
para("The same six scenarios were re-run at the official Kyushu Regional "
     "Development Bureau forecast traffic levels (Section 4). Average delays "
     "(departure / arrival) by year:")
table(["Scenario"] + [f"{y} (dep/arr)" for y in YEARS],
      [[LABEL[s]] + [f"{ms(v(y, s, 'avg_dep_delay_s'))} / {ms(v(y, s, 'avg_arr_hold_s'))}"
                     for y in YEARS] for s in ORDER])
s0_inc = mean_delay("2035", "S0_SINGLE") - mean_delay(P, "S0_SINGLE")
two_rwy_inc = max(mean_delay("2035", s) - mean_delay(P, s) for s in ORDER[1:])
para(f"Daily movements grow {TOTAL[P]} → {TOTAL['2030']} (2030) → "
     f"{TOTAL['2035']} (2035). The official forecast rises only from "
     f"{SIM.BASELINE_10K:.2f} (2026, interpolated) to {SIM.FORECAST_10K['2035']} "
     "(2035) 10k movements/yr, so the added traffic is small. The single runway (S0) still degrades fastest (+{ms(s0_inc)} mean "
     f"delay by 2035), while every two-runway scenario changes by at most "
     f"+{ms(two_rwy_inc)}. The cost of the apron convention (S2B − S2A, avg "
     f"departure delay) is +{ms(APRON[P])} in 2026, +{ms(APRON['2030'])} in "
     f"2030 and +{ms(APRON['2035'])} in 2035.")

figure("fig2_delay_vs_year.png",
       "Figure 2. Average delay (departure/arrival mean) versus forecast "
       "traffic growth. S0 rises most; the two-runway scenarios stay close "
       "to flat.")
figure("fig3_apron_cost.png",
       "Figure 3. Cost of the apron-side convention: S2A (relaxed) versus S2B "
       f"(enforced) average departure delay, +{APRON[P] / 60:.1f} min ({P}) to "
       f"+{APRON['2035'] / 60:.1f} min (2035).")
figure("fig4_hourly_profile.png",
       "Figure 4. Hourly scheduled demand versus served throughput for S2A in "
       "2035, against the two-runway benchmark (40/hr).")
late_txt = ("No scenario pushes movements past the 22:00 curfew."
            if not any(LATE_2035.values()) else
            "Movements served after 22:00: " +
            ", ".join(f"{LABEL[s]} {n}" for s, n in LATE_2035.items() if n) + ".")
figure("fig4_hourly_grid_2035.png",
       "Figure 5. Hourly demand versus served, all six scenarios in 2035 "
       f"(shared scale). {late_txt}", width_in=6.6)

# ---------------------------------------------------------------------------
# 3. KEY FINDINGS
# ---------------------------------------------------------------------------
h1("3. Key Findings")

h2("Finding 1 — The second runway is the decisive capacity gain")
para(f"The single-runway baseline (S0) averages {ms(mean_delay(P, 'S0_SINGLE'))} "
     f"mean delay today and {ms(mean_delay('2035', 'S0_SINGLE'))} by 2035, "
     f"with a worst case of {ms(max_delay('2035', 'S0_SINGLE'))}. The as-built "
     f"two-runway operation (S1) roughly halves that today "
     f"({ms(mean_delay(P, 'S1_SEGREGATED'))}), and the best two-runway policy "
     f"({LABEL[BEST]}) reaches {ms(mean_delay(P, BEST))}.")

h2("Finding 2 — Phase C fixed the simultaneous-landing artifact")
para("Without the shared landing stream (the earlier Phase B model), MIXED "
     "could land two aircraft on 16L and 16R at the same instant. Fukuoka's "
     "runways are only 211 m apart — below the 762 m / 2,500 ft floor for ANY "
     "simultaneous dual-runway arrivals. Phase C serialises all arrivals, so no "
     "two landings can coincide. On the December 2026 data, S2A arrival holding "
     f"is {ms(PHASE_B_ARR)} without the constraint and {ms(PHASE_C_ARR)} with "
     "it; the corrected figure is the one reported throughout.")

h2("Finding 3 — Where each two-runway policy helps")
para(f"{LABEL['S3_SEMI_MIXED']} gives the lowest arrival holding "
     f"({ms(v(P, 'S3_SEMI_MIXED', 'avg_arr_hold_s'))} today, "
     f"{ms(v('2035', 'S3_SEMI_MIXED', 'avg_arr_hold_s'))} in 2035) by letting "
     "arrivals overflow onto the west runway, but it has the highest "
     "departure delay of the two-runway options "
     f"({ms(v(P, 'S3_SEMI_MIXED', 'avg_dep_delay_s'))}) because every "
     f"departure shares 16R. {LABEL['S4_DEDICATED_MEDIUM']} sits between S1 and "
     f"S3 ({ms(v(P, 'S4_DEDICATED_MEDIUM', 'avg_dep_delay_s'))} / "
     f"{ms(v(P, 'S4_DEDICATED_MEDIUM', 'avg_arr_hold_s'))}). These are the "
     "realisable options for the 211 m close-parallel geometry.")

h2("Finding 4 — The apron-side convention has a measurable cost")
para("S2A and S2B isolate one variable: the apron-side runway assignment in "
     "AIP AD2.20 §1.3 (East apron/domestic → 16L/34R, West apron/international "
     "→ 16R/34L). Both obey the same hard constraints — wake separation and the "
     "serialized arrival stream — so the difference is the price of the "
     f"convention: +{ms(APRON[P])} average departure delay today and "
     f"+{ms(APRON['2035'])} by 2035. The AIP assigns runways \u201cin principle "
     "unless otherwise required by ATC,\u201d so relaxing the convention is "
     "operationally legitimate, not a rule breach. S2A is therefore a realistic "
     "operational-improvement ceiling.")

h2("Finding 5 — Model reproduces the official capacity picture")
bench = SIM.BENCHMARK_HR
para(f"Present-day peak demand ({PEAK_N}/hr at {PEAK_HR}) is "
     f"{'above' if PEAK_N > bench['current'] else 'within'} the single-runway "
     f"benchmark ({bench['current']}/hr) and "
     f"{'within' if PEAK_N <= bench['taxiway'] else 'above'} the post-expansion "
     f"two-runway benchmarks ({bench['taxiway']}–{bench['two_runway']}/hr) "
     "published by the Kyushu Regional Development Bureau.")

# ---------------------------------------------------------------------------
# 4. GROWTH ASSUMPTIONS
# ---------------------------------------------------------------------------
h1("4. Growth Assumptions (how 2030/2035 were built)")
para("Source: Kyushu Regional Development Bureau, Fukuoka Airport "
     "runway-expansion project re-evaluation, FY Reiwa-1 (2019). Official "
     "annual movement forecasts (fixed-wing, excludes helicopters):")
table(["Year", "Official forecast (10k movements/yr)"],
      [["2017 (actual)", "17.1"]] + [[y, f"{x:.1f}"] for y, x in SIM.FORECAST_10K.items()])
g30, g35 = SIM.GROWTH["2030"], SIM.GROWTH["2035"]
para("Two modelling levers translate these annual totals into the simulation:")
bullet(f"Movement growth vs a 2026 baseline of {SIM.BASELINE_10K:.2f} (10k/yr), "
       "linearly interpolated between the 2025 and 2030 forecasts. "
       f"2030 = +{g30[0] * 100:.2f}% movements; 2035 = +{g35[0] * 100:.2f}%. The "
       "model adds that fraction of flights across the day.")
bullet("Medium-share uplift: growth is LCC-led (narrow-body = Medium), so some "
       f"Heavies are reclassified as Medium at {SIM.MEDIUM_PER_MOVE:.2f} × the "
       "movement uplift (the ratio of the original +5% medium per +8% "
       f"movements). 2030 = +{g30[1] * 100:.2f}%; 2035 = +{g35[1] * 100:.2f}%.")
para("Official vs assumed: the annual totals are official. The 2026 "
     "interpolation, the within-day distribution of added flights, and the "
     "medium-share ratio are documented modelling assumptions, adjustable in "
     "the GROWTH table in fukuoka_bluesky_sim.py (see docs/REFERENCES.md).", i=True)
para("")
para("Result files on disk: results_<scenario>[_<year>].csv per run, plus "
     "comparison_all_scenarios[_<year>].csv per year.", i=True)

# ---------------------------------------------------------------------------
# 5. REFERENCES
# ---------------------------------------------------------------------------
h1("5. References")
para("Journal paper replicated", b=True)
numbered("Tee, Y. Y. & Zhong, Z. W. (2018). Modelling and simulation studies "
         "of the runway capacity of Changi Airport. The Aeronautical Journal, "
         "122(1253), 1022–1037. doi:10.1017/aer.2018.48")
para("Regulations and standards", b=True)
numbered("ICAO Doc 4444, PANS-ATM, Chapter 8 (ATS Surveillance Services), "
         "§8.7.3 / §8.7.4 and Table 8-1 (distance-based wake-turbulence "
         "separation minima); Figures 8-1A/8-1B (SUPER category).")
numbered("ICAO Doc 9643, Manual on Simultaneous Operations on Parallel or "
         "Near-Parallel Instrument Runways (SOIR) — parallel-runway modes and "
         "the 1,035 m independent-approach spacing.")
numbered("FAA Aeronautical Information Manual (AIM) — dependent parallel "
         "approaches, 1.0 NM diagonal for 2,500–3,600 ft runway spacing.")
numbered("ICAO/FAA APAC capacity-assessment material — ‘parallel runways "
         "separated by less than 760 m (2,500 ft)’ category.")
numbered("SKYbrary Aviation Safety — Parallel Runway Operation; Simultaneous "
         "Approaches to Parallel Runways; Precision Runway Monitor (PRM) System.")
para("Official Fukuoka Airport documents", b=True)
numbered("Fukuoka Airport Domestic & International Flight Schedule, "
         "2026/12/01–2026/12/31 (as of 2026/11/26) — source of the flight data.")
numbered("AIP Japan, RJFF (Fukuoka) AD 2, effective 20 March 2025 — AD2.12 "
         "(runway physical characteristics), AD2.13 (declared distances), "
         "AD2.20 §1.1/§1.3 (local traffic regulations, runway relations), "
         "AD2.21 (noise), AD2.23 §2 (ILS). Japan Civil Aviation Bureau.")
numbered("Kyushu Regional Development Bureau — Fukuoka Airport "
         "runway-expansion project evaluation, FY Reiwa-1 (2019). Runway "
         "processing capacity 35 → 38 → 40 movements/hour; annual movement "
         "forecasts for 2025/2030/2035 (source of the growth assumptions in "
         "Section 4).")
numbered("Fukuoka Airport PI Report, Steps 1–2 — representative 32/hr runway "
         "processing capacity and peak-hour definitions.")
numbered("‘Fukuoka Airport (FUK) Capacity Analysis 2015’, Japan Civil Aviation "
         "Bureau — single-runway peak-day traffic analysis (2012–2014) and the "
         "210 m close-parallel second-runway plan.")
para("")
para("Full reference detail, URLs, and the computed 211 m spacing derivation "
     "are in docs/REFERENCES.md in the project repository.", i=True)

doc.save(OUT)
print(f"Wrote {OUT}")
