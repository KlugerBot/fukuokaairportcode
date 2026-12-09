"""
Generate the findings Word document (seven-scenario, dependent-staggered model).

Summarises the S0-S5 runway-capacity simulation for the December 2026 Fukuoka
schedule at three traffic levels (present 2026, and official-forecast growth
years 2030 and 2035). Dual-runway arrivals follow the FAA AIM 5-4-14(e)
dependent-staggered model (1.5 NM diagonal across 16L/16R).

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
BASE = base_dir()

S0, S1, S2 = "S0_SINGLE_PRE2025", "S1_CURRENT_AIP", "S2_DEPENDENT_STAGGERED"
S3A, S3B = "S3A_MIXED_RELAXEDAPRONRULES", "S3B_MIXED_CURRENTAPRONRULES"
S4, S5 = "S4_SEMI_MIXED", "S5_DEDICATED_MEDIUM"
ORDER = [S0, S1, S2, S3A, S3B, S4, S5]
EQUIP = {S2, S3A, S3B, S4, S5}                    # need 16R approach aids
NAME = {
    S0: "S0 SINGLE (pre-2025)", S1: "S1 CURRENT AIP", S2: "S2 DEPENDENT-STAGGERED",
    S3A: "S3A MIXED (apron relaxed)", S3B: "S3B MIXED (apron enforced)",
    S4: "S4 SEMI-MIXED", S5: "S5 DEDICATED-MEDIUM",
}
WHAT = {
    S0: "One runway (16/34), all traffic. Historical 'before'.",
    S1: "Published mode today: 16L all arrivals + east-apron deps; 16R west-apron deps only.",
    S2: "Both runways take arrivals, 1.5 NM diagonal stagger (AIM 5-4-14(e)); deps by apron side.",
    S3A: "Both runways mixed, apron convention lifted: any flight either runway. Operational ceiling.",
    S3B: "Both runways mixed, apron convention kept: DOM→16L, INT→16R, arr & dep.",
    S4: "Arrivals→16L; 16R = deps + overflow arrivals.",
    S5: "16R dedicated to Medium arrivals to cut wake gaps.",
}


def label(s):
    return NAME[s] + (" *" if s in EQUIP else "")


# ---------------------------------------------------------------------------
# Load simulation output
# ---------------------------------------------------------------------------
def _cmp_path(year):
    return os.path.join(BASE, f"comparison_all_scenarios{'' if year == YEARS[0] else '_' + year}.csv")


def _res_path(sc, year):
    return os.path.join(BASE, f"results_{sc if year == YEARS[0] else sc + '_' + year}.csv")


def load_comparison():
    data = {}
    for y in YEARS:
        p = _cmp_path(y)
        if not os.path.isfile(p):
            sys.exit(f"Missing {p}\nRun first:  python fukuoka_bluesky_sim.py --all --all-years")
        data[y] = {r["scenario"]: r for r in csv.DictReader(open(p, encoding="utf-8"))}
    return data


def peak_delays(sc, year, hour):
    """(avg dep, avg arr) delay in s for flights SCHEDULED in the given hour."""
    dep, arr = [], []
    for r in csv.DictReader(open(_res_path(sc, year), encoding="utf-8")):
        if int(r["sched"].split(":")[0]) == hour:
            (dep if r["movement"] == "DEP" else arr).append(float(r["delay_s"]))
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    return avg(dep), avg(arr)


def late_count(sc, year):
    """Movements served after the 22:00 curfew (spillover)."""
    return sum(1 for r in csv.DictReader(open(_res_path(sc, year), encoding="utf-8"))
               if r["actual"] > "22:00:00")


def load_sim():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "fukuoka_bluesky_sim.py")
    spec = importlib.util.spec_from_file_location("fuk_sim", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


D = load_comparison()
SIM = load_sim()
P = YEARS[0]


def v(y, s, k): return float(D[y][s][k])
def dep(y, s): return v(y, s, "avg_dep_delay_s")
def arr(y, s): return v(y, s, "avg_arr_hold_s")
def mx(y, s): return max(v(y, s, "max_dep_delay_s"), v(y, s, "max_arr_hold_s"))
def mean(y, s): return (dep(y, s) + arr(y, s)) / 2
def sec(x): return f"{x:.0f}"


row0 = D[P][S0]
TOTAL = {y: int(D[y][S0]["total"]) for y in YEARS}
N_ARR, N_DEP = int(row0["arrivals"]), int(row0["departures"])
PEAK_LBL, PEAK_N = row0["peak_demand_hour"], int(row0["peak_demand_count"])
PEAK_H = int(PEAK_LBL.split(":")[0])
PK = {s: peak_delays(s, P, PEAK_H) for s in ORDER}
APRON = {y: dep(y, S3B) - dep(y, S3A) for y in YEARS}
LATE = {s: late_count(s, "2035") for s in ORDER}
N_HEAVY = sum(1 for f in SIM.load_flights(SIM.INPUT_CSV, P) if f["wake"] == "H")
g30, g35 = SIM.GROWTH["2030"], SIM.GROWTH["2035"]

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


# ---------------------------------------------------------------------------
# TITLE
# ---------------------------------------------------------------------------
doc.add_heading("Fukuoka Airport Runway-Capacity Simulation — Findings", level=0)
sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub.add_run("BlueSky-based study. December 2026 schedule, seven runway scenarios "
            "(S0, S1, S2, S3A, S3B, S4, S5), three traffic levels "
            "(2026 / 2030 / 2035).").italic = True
doc.add_paragraph()
para("Scope note: delays are per-movement queueing delay measured against each "
     "flight's scheduled time, in SECONDS, using ICAO Doc 4444 wake-separation "
     "minima. Dual-runway arrivals are modelled as a DEPENDENT STAGGERED stream "
     "with a 1.5 NM diagonal across the two close-parallel runways (FAA AIM "
     "5-4-14(e)); independent simultaneous parallel approaches are excluded "
     "because FUK's 210.6 m spacing is below the 4,300 ft AIM 5-4-15 floor. "
     "Scenarios marked * land aircraft on 16R and are '16R-equipped' "
     "counterfactuals (see Section 3). Full citations in docs/REFERENCES.md.", i=True)

# ---------------------------------------------------------------------------
# 1. SCENARIO SET
# ---------------------------------------------------------------------------
h1("1. Scenario Set")
para("Seven scenarios span the historical baseline, the current published AIP "
     "mode, and the regulation-permitted dual-runway options. Scenarios marked "
     "* put arrivals on 16R and therefore require 16R to be fitted with an "
     "approach-aid system (it currently has Nil approach lighting).")
table(["Scenario", "What it is", "16R equip?"],
      [[NAME[s], WHAT[s], ("yes *" if s in EQUIP else ("n/a" if s == S0 else "no (as-equipped)"))]
       for s in ORDER])
para("Excluded by geometry: independent simultaneous parallel approaches "
     "(Changi 2d/2e) need ≥4,300 ft spacing; FUK has 210.6 m (691 ft).", i=True)

# ---------------------------------------------------------------------------
# 2. PRESENT-DAY RESULTS
# ---------------------------------------------------------------------------
h1(f"2. Present-Day Results (December 2026, {TOTAL[P]} movements)")
para("Average per-movement delay, in seconds, over the whole operating day "
     f"(07:00–22:00), and for flights scheduled in the peak hour ({PEAK_LBL}):")
table(["Scenario", "Avg dep (s)", "Avg arr (s)", "Max delay (s)",
       f"Peak {PEAK_LBL} dep / arr (s)"],
      [[label(s), sec(dep(P, s)), sec(arr(P, s)), sec(mx(P, s)),
        f"{sec(PK[s][0])} / {sec(PK[s][1])}"] for s in ORDER])
para(f"Peak demand is {PEAK_N} movements/hour at {PEAK_LBL}. All scenarios process "
     f"the same {TOTAL[P]} movements ({N_ARR} arrivals, {N_DEP} departures; "
     f"{N_HEAVY} Heavy). The current AIP (S1, as-equipped today) averages "
     f"{sec(dep(P, S1))} s departure / {sec(arr(P, S1))} s arrival delay. Equipping "
     "16R for arrivals and running a dependent-staggered operation (S2) cuts "
     f"arrival holding to {sec(arr(P, S2))} s, about {arr(P, S1) / arr(P, S2):.1f}× lower.")
figure("fig1_present_day_delays_allday.png",
       "Figure 1. Present-day (December 2026) average delay by scenario, whole "
       "operating day, in seconds. * = requires 16R equipped for arrivals.")
figure("fig1_present_day_delays_peak.png",
       f"Figure 2. Same comparison for flights scheduled in the peak hour "
       f"({PEAK_LBL}). S1 holds peak-hour arrivals {sec(PK[S1][1])} s on average, "
       f"versus {sec(PK[S2][1])} s for S2.")

# ---------------------------------------------------------------------------
# 3. THE 16R-EQUIPMENT ARGUMENT
# ---------------------------------------------------------------------------
h1("3. Why 16R Equipment Matters (the central finding)")
para("16R/34L currently has Nil approach lighting (AIP AD2.12/AD2.23): no "
     "PALS, no touchdown-zone lights, no distance markers. As-equipped it can "
     "only serve departures, which is exactly the current AIP mode (S1). The "
     "simulation shows what equipping 16R for arrivals would buy:")
bullet(f"Arrival holding today: S1 (as-equipped) {sec(arr(P, S1))} s → S2 "
       f"(dependent-staggered, 16R equipped) {sec(arr(P, S2))} s. In the peak hour: "
       f"{sec(PK[S1][1])} s → {sec(PK[S2][1])} s.")
bullet("The gain does not need independent parallel approaches: FUK's 210.6 m "
       "spacing forbids those (AIM 5-4-15), but AIM 5-4-14(e) permits DEPENDENT "
       "STAGGERED parallel arrivals with a 1.5 NM diagonal at sub-2500 ft "
       "spacing, which is what S2 models.")
para("The dual-arrival scenarios (S2–S5) are achievable only if 16R is equipped, "
     "and they quantify the delay reduction that equipment would deliver.", i=True)

# ---------------------------------------------------------------------------
# 4. GROWTH RESULTS
# ---------------------------------------------------------------------------
h1("4. Future-Growth Results (2030 and 2035)")
para("The same seven scenarios re-run at the official Kyushu Regional "
     "Development Bureau forecast traffic (Section 6). Average delay "
     "(departure / arrival), in seconds, by year:")
table(["Scenario"] + [f"{y} (dep/arr)" for y in YEARS],
      [[label(s)] + [f"{sec(dep(y, s))} / {sec(arr(y, s))}" for y in YEARS] for s in ORDER])
two_rwy_max = max(mean("2035", s) - mean(P, s) for s in ORDER[1:])
late_txt = ("No scenario pushes movements past the 22:00 curfew in 2035."
            if not any(LATE.values()) else "Movements served after 22:00 in 2035: "
            + ", ".join(f"{NAME[s]} {n}" for s, n in LATE.items() if n) + ".")
para(f"Daily movements grow {TOTAL[P]} → {TOTAL['2030']} (2030) → {TOTAL['2035']} "
     f"(2035). The official forecast rises only from {SIM.BASELINE_10K:.2f} (2026, "
     f"interpolated) to {SIM.FORECAST_10K['2035']} (2035) 10k movements/yr, so the "
     f"added traffic is small. The single runway (S0) degrades most "
     f"({sec(mean(P, S0))} → {sec(mean('2035', S0))} s mean delay); every two-runway "
     f"scenario changes by at most +{sec(two_rwy_max)} s. S1 arrival holding goes "
     f"{sec(arr(P, S1))} → {sec(arr('2035', S1))} s, while S2 stays at "
     f"{sec(arr(P, S2))} → {sec(arr('2035', S2))} s. {late_txt}")
figure("fig2_delay_vs_year_allday.png",
       "Figure 3. Average delay (dep/arr mean, seconds) versus forecast traffic "
       "growth, whole day.")
figure("fig2_delay_vs_year_peak.png",
       f"Figure 4. Same growth view for the peak hour ({PEAK_LBL}) only.")
figure("fig3_apron_cost_allday.png",
       "Figure 5. Cost of the apron-side convention: S3A (relaxed) versus S3B "
       f"(enforced) average departure delay, +{sec(APRON[P])} s ({P}) to "
       f"+{sec(APRON['2035'])} s (2035).")
figure("fig4_hourly_grid_2035.png",
       "Figure 6. Hourly demand versus served, all seven scenarios in 2035 "
       f"(shared scale; peak hour {PEAK_LBL} shaded).", width_in=6.6)

# ---------------------------------------------------------------------------
# 5. KEY FINDINGS
# ---------------------------------------------------------------------------
h1("5. Key Findings")

h2("Finding 1 — The second runway is the decisive capacity gain")
para(f"The pre-2025 single runway (S0) averages {sec(mean(P, S0))} s mean delay "
     f"today and {sec(mean('2035', S0))} s by 2035 (worst case {sec(mx('2035', S0))} s). "
     f"The current two-runway AIP mode (S1) brings that to {sec(mean(P, S1))} s today.")

h2("Finding 2 — Equipping 16R for arrivals is the next decisive step")
para("The current AIP (S1) keeps 16R departures-only because it has no approach "
     "aids. Equipping 16R and running dependent-staggered arrivals (S2) cuts "
     f"arrival holding from {sec(arr(P, S1))} s to {sec(arr(P, S2))} s today "
     f"({sec(arr('2035', S1))} s → {sec(arr('2035', S2))} s in 2035).")

h2("Finding 3 — Dependent-staggered is the regulation-faithful dual-arrival mode")
para("FUK cannot use independent simultaneous parallel approaches (210.6 m ≪ "
     "4,300 ft, AIM 5-4-15). It CAN use dependent staggered approaches with a "
     "1.5 NM diagonal (AIM 5-4-14(e)). S2 models exactly this; the earlier "
     "fully-serialized arrival model was over-conservative and has been replaced.")

h2("Finding 4 — The apron-side convention has a measurable cost")
para("S3A and S3B isolate one variable: the apron-side runway assignment (AIP "
     "AD2.20 §1.3), a published default ATC may override 'in principle'. Both "
     "obey the same hard constraints, so the gap is the cost of the convention: "
     f"+{sec(APRON[P])} s average departure delay today ({sec(dep(P, S3B))} − "
     f"{sec(dep(P, S3A))}), +{sec(APRON['2035'])} s in 2035.")

h2("Finding 5 — S4 and S5 are middle-ground options")
para(f"S4 SEMI-MIXED keeps arrival holding low ({sec(arr(P, S4))} s today, "
     f"{sec(arr('2035', S4))} s in 2035) by overflowing arrivals onto 16R, at the "
     f"cost of {sec(dep(P, S4))} s average departure delay because every departure "
     f"uses 16R. S5 DEDICATED-MEDIUM gives {sec(dep(P, S5))} s / {sec(arr(P, S5))} s. "
     "Both require 16R equipped.")

h2("Finding 6 — Model reproduces the official capacity picture")
b = SIM.BENCHMARK_HR
para(f"Present-day peak demand ({PEAK_N}/hr at {PEAK_LBL}) is "
     f"{'above' if PEAK_N > b['current'] else 'within'} the single-runway benchmark "
     f"({b['current']}/hr) and {'within' if PEAK_N <= b['taxiway'] else 'above'} the "
     f"post-expansion two-runway benchmarks ({b['taxiway']}–{b['two_runway']}/hr) "
     "published by the Kyushu Regional Development Bureau.")

# ---------------------------------------------------------------------------
# 6. GROWTH ASSUMPTIONS
# ---------------------------------------------------------------------------
h1("6. Growth Assumptions (how 2030/2035 were built)")
para("Source: Kyushu Regional Development Bureau, Fukuoka Airport "
     "runway-expansion project re-evaluation, FY Reiwa-1 (2019). Official "
     "annual movement forecasts (fixed-wing, excludes helicopters):")
table(["Year", "Official forecast (10k movements/yr)"],
      [["2017 (actual)", "17.1"]] + [[y, f"{x:.1f}"] for y, x in SIM.FORECAST_10K.items()])
para("Two modelling levers translate these annual totals into the simulation:")
bullet(f"Movement growth vs a 2026 baseline of {SIM.BASELINE_10K:.2f} (10k/yr), "
       "linearly interpolated between the 2025 and 2030 forecasts. "
       f"2030 = +{g30[0] * 100:.2f}% movements; 2035 = +{g35[0] * 100:.2f}%. "
       "The added flights are copies of Medium (narrow-body) flights, spread "
       "evenly over the day and shifted +30 min, because the growth is LCC-led.")
bullet("Medium-share uplift: growth is LCC-led (narrow-body = Medium), so some "
       f"Heavies are reclassified as Medium at {SIM.MEDIUM_PER_MOVE:.2f} × the "
       "movement uplift (the original +5% medium per +8% movements). "
       f"2030 = +{g30[1] * 100:.2f}%; 2035 = +{g35[1] * 100:.2f}%.")
para("Official vs assumed: the annual totals are official. The 2026 "
     "interpolation, the within-day distribution of added flights, and the "
     "medium-share ratio are modelling assumptions, set in the GROWTH table in "
     "fukuoka_bluesky_sim.py (see docs/REFERENCES.md).", i=True)
para("")
para("Result files on disk: results_<scenario>[_<year>].csv per run, plus "
     "comparison_all_scenarios[_<year>].csv per year. Figures in "
     "output/figures/ (ALL-DAY and PEAK-HOUR variants).", i=True)

# ---------------------------------------------------------------------------
# 7. REFERENCES
# ---------------------------------------------------------------------------
h1("7. References")
para("Journal paper replicated", b=True)
numbered("Tee, Y. Y. & Zhong, Z. W. (2018). Modelling and simulation studies "
         "of the runway capacity of Changi Airport. The Aeronautical Journal, "
         "122(1253), 1022–1037. doi:10.1017/aer.2018.48")
para("Regulations and standards", b=True)
numbered("ICAO Doc 4444, PANS-ATM, Chapter 8, §8.7.3/§8.7.4 and Table 8-1 "
         "(distance-based wake-turbulence separation minima).")
numbered("FAA Aeronautical Information Manual (AIM), 12 Oct 2017, §5-4-14 "
         "Parallel ILS Approaches (Dependent) — incl. 5-4-14(e) staggered "
         "dependent approaches <2500 ft spacing, 1.5 NM diagonal; §5-4-15 "
         "Simultaneous Independent approaches (4,300 ft floor — excludes FUK).")
numbered("ICAO Doc 9643, Manual on Simultaneous Operations on Parallel or "
         "Near-Parallel Instrument Runways (SOIR).")
numbered("SKYbrary Aviation Safety — Parallel Runway Operation; Simultaneous "
         "Approaches to Parallel Runways; Precision Runway Monitor (PRM).")
para("Official Fukuoka Airport documents", b=True)
numbered("Fukuoka Airport Domestic & International Flight Schedule, "
         "2026/12/01–2026/12/31 (as of 2026/11/26) — source of the flight data.")
numbered("AIP Japan, RJFF (Fukuoka) AD 2, effective 20 March 2025 — AD2.12 "
         "(runway physical characteristics; 210.6 m spacing; 16R Nil approach "
         "lighting), AD2.13 (declared distances), AD2.20 §1.1/§1.3 (local "
         "traffic regulations, apron-side runway relations), AD2.21 (noise), "
         "AD2.23 §2 (ILS). Japan Civil Aviation Bureau.")
numbered("Kyushu Regional Development Bureau — Fukuoka Airport "
         "runway-expansion project evaluation, FY Reiwa-1 (2019). Runway "
         "processing capacity 35 → 38 → 40 movements/hour; annual movement "
         "forecasts for 2025/2030/2035 (source of the growth assumptions, Section 6).")
numbered("Fukuoka Airport PI Report, Steps 1–2 — representative 32/hr runway "
         "processing capacity and peak-hour definitions.")
numbered("‘Fukuoka Airport (FUK) Capacity Analysis 2015’, Japan Civil Aviation "
         "Bureau — single-runway peak-day traffic analysis (2012–2014) and the "
         "210 m close-parallel second-runway plan.")
para("")
para("Full reference detail, URLs, the 210.6 m spacing derivation, and the "
     "dependent-parallel (AIM 5-4-14) basis are in docs/REFERENCES.md.", i=True)

doc.save(OUT)
print(f"Wrote {OUT}")
