"""
Generate the findings Word document (results of the seven runway scenarios).

Summarises the S0-S5 runway-capacity simulation for the June 2023 Fukuoka
schedule at three traffic levels (present 2023, and official-forecast growth
years 2030 and 2035), under the dependent-staggered (AIM 5-4-14) arrival model.

Run:  python src/make_findings_doc.py
Out:  <base dir>/output/Fukuoka_Findings.docx

Delays are reported in SECONDS (per-movement queueing delay vs schedule), to
match the figure pack produced by make_charts.py.
"""

import os

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from paths import out, output_dir

OUT = out("Fukuoka_Findings.docx")
FIG_DIR = os.path.join(output_dir(), "figures")   # PNGs written by make_charts.py

doc = Document()
doc.styles["Normal"].font.name = "Calibri"
doc.styles["Normal"].font.size = Pt(11)


def h1(t): return doc.add_heading(t, level=1)
def h2(t): return doc.add_heading(t, level=2)
def para(t, b=False, i=False):
    p = doc.add_paragraph(); r = p.add_run(t); r.bold = b; r.italic = i; return p
def bullet(t): return doc.add_paragraph(t, style="List Bullet")
def numbered(t): return doc.add_paragraph(t, style="List Number")


def table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    for i, htext in enumerate(headers):
        c = t.rows[0].cells[i]; c.text = ""
        c.paragraphs[0].add_run(htext).bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    return t


def figure(filename, caption, width_in=6.2):
    """Embed a PNG from output/figures/ with an italic caption. Graceful
    placeholder if the figure is missing (run: python make_charts.py)."""
    path = os.path.join(FIG_DIR, filename)
    if os.path.isfile(path):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(path, width=Inches(width_in))
    else:
        para(f"[figure {filename} not found — run: python make_charts.py]", i=True)
    cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.add_run(caption).italic = True
    return cap


# ---------------------------------------------------------------------------
# TITLE
# ---------------------------------------------------------------------------
doc.add_heading("Fukuoka Airport Runway-Capacity Simulation — Findings", level=0)
sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
sub.add_run("BlueSky-based study. June 2023 schedule, seven runway scenarios "
            "(S0, S1, S2, S3A, S3B, S4, S5), three traffic levels "
            "(2023 / 2030 / 2035).").italic = True
doc.add_paragraph()
para("Scope note: delays are per-movement queueing delay measured against each "
     "flight's scheduled time, in SECONDS, using ICAO Doc 4444 wake-separation "
     "minima. Dual-runway arrivals are modelled as a DEPENDENT STAGGERED stream "
     "with a 1.5 NM diagonal across the two close-parallel runways (FAA AIM "
     "5-4-14(e)); independent simultaneous parallel approaches are excluded "
     "because FUK's 210.6 m spacing is below the 4,300 ft AIM 5-4-15 floor. "
     "Scenarios marked * land aircraft on 16R and are '16R-equipped' "
     "counterfactuals (see Section 3). Full citations in docs/REFERENCES.md.",
     i=True)

# ---------------------------------------------------------------------------
# 1. SCENARIO SET
# ---------------------------------------------------------------------------
h1("1. Scenario Set")
para("Seven scenarios span the historical baseline, the current published AIP "
     "mode, and the regulation-permitted dual-runway options. Scenarios marked "
     "* put arrivals on 16R and therefore require 16R to be fitted with an "
     "approach-aid system in the future (it currently has Nil approach "
     "lighting); they are '16R-equipped' counterfactuals whose value is to "
     "quantify the benefit of equipping 16R.")
table(
    ["Scenario", "What it is", "16R equip?"],
    [
        ["S0 SINGLE (pre-2025)", "One runway (16/34), all traffic. Historical 'before'.", "n/a"],
        ["S1 CURRENT AIP (semi-mixed)", "Published mode today: 16L all arrivals + east-apron deps; 16R west-apron deps only.", "no (as-equipped)"],
        ["S2 DEPENDENT-STAGGERED", "Both runways take arrivals, 1.5 NM diagonal stagger (AIM 5-4-14(e)); deps by apron side.", "yes *"],
        ["S3A MIXED (apron relaxed)", "Both runways mixed, apron convention lifted: any flight either runway. Operational ceiling.", "yes *"],
        ["S3B MIXED (apron enforced)", "Both runways mixed, apron convention kept: DOM→16L, INT→16R, arr & dep.", "yes *"],
        ["S4 SEMI-MIXED", "Arrivals→16L; 16R = deps + overflow arrivals.", "yes *"],
        ["S5 DEDICATED-MEDIUM", "16R dedicated to Medium arrivals to cut wake gaps.", "yes *"],
    ],
)
para("Excluded by geometry: independent simultaneous parallel approaches "
     "(Changi 2d/2e) need ≥4,300 ft spacing; FUK has 210.6 m (691 ft).", i=True)

# ---------------------------------------------------------------------------
# 2. PRESENT-DAY RESULTS
# ---------------------------------------------------------------------------
h1("2. Present-Day Results (June 2023, 455 movements)")
para("Average per-movement delay, in seconds, over the whole operating day "
     "(07:00–22:00):")
table(
    ["Scenario", "Avg dep delay (s)", "Avg arr holding (s)", "Max delay (s)"],
    [
        ["S0 SINGLE (pre-2025)", "592", "573", "1658"],
        ["S1 CURRENT AIP", "257", "326", "1026"],
        ["S2 DEPENDENT-STAGGERED *", "163", "57", "900"],
        ["S3A MIXED (apron relaxed) *", "46", "58", "450"],
        ["S3B MIXED (apron enforced) *", "212", "235", "900"],
        ["S4 SEMI-MIXED *", "215", "66", "960"],
        ["S5 DEDICATED-MEDIUM *", "216", "160", "1020"],
    ],
)
para("Peak demand is 36 movements/hour at 09:00. The current AIP (S1, "
     "as-equipped today) averages 257 s departure / 326 s arrival delay. "
     "Equipping 16R for arrivals and running a dependent-staggered operation "
     "(S2) cuts arrival holding to 57 s — roughly a six-fold reduction — which "
     "is the core argument for installing approach aids on 16R.")

figure("fig1_present_day_delays_allday.png",
       "Figure 1. Present-day (June 2023) average delay by scenario, whole "
       "operating day. Delays in seconds. * = requires 16R equipped for arrivals.")

figure("fig1_present_day_delays_peak.png",
       "Figure 2. Same comparison restricted to flights scheduled in the PEAK "
       "HOUR (09:00). The peak-hour view sharpens the contrast: S1 (current "
       "AIP) holds arrivals ~495 s in the peak, versus ~105 s for S2.")

# ---------------------------------------------------------------------------
# 3. THE 16R-EQUIPMENT ARGUMENT
# ---------------------------------------------------------------------------
h1("3. Why 16R Equipment Matters (the central finding)")
para("16R/34L currently has Nil approach lighting (AIP AD2.12/AD2.23): no "
     "PALS, no touchdown-zone lights, no distance markers. As-equipped it can "
     "only serve departures, which is exactly the current AIP mode (S1). The "
     "simulation shows what equipping 16R for arrivals would buy:")
bullet("Arrival holding today: S1 (as-equipped) 326 s → S2 (dependent-staggered, "
       "16R equipped) 57 s. In the peak hour the gap is even larger (≈495 s → "
       "≈105 s).")
bullet("The gain is possible without independent parallel approaches: FUK's "
       "210.6 m spacing forbids those (AIM 5-4-15), but AIM 5-4-14(e) permits "
       "DEPENDENT STAGGERED parallel arrivals with a 1.5 NM diagonal at "
       "sub-2500 ft spacing — which is what S2 models.")
para("This reframes the study as an infrastructure-investment case: the dual-"
     "arrival scenarios (S2–S5) are achievable only if 16R is equipped, and "
     "they quantify the delay reduction that equipment would deliver — "
     "strengthening the argument to install approach aids on 16R.", i=True)

# ---------------------------------------------------------------------------
# 4. GROWTH RESULTS
# ---------------------------------------------------------------------------
h1("4. Future-Growth Results (2030 and 2035)")
para("The same seven scenarios re-run at the official Kyushu Regional "
     "Development Bureau forecast traffic (Section 6). Average delay "
     "(departure / arrival), in seconds, by year:")
table(
    ["Scenario", "2023 (dep/arr)", "2030 (dep/arr)", "2035 (dep/arr)"],
    [
        ["S0 SINGLE (pre-2025)", "592 / 573", "1857 / 1963", "2332 / 2620"],
        ["S1 CURRENT AIP", "257 / 326", "440 / 508", "475 / 562"],
        ["S2 DEPENDENT-STAGGERED *", "163 / 57", "190 / 61", "187 / 64"],
        ["S3A MIXED (apron relaxed) *", "46 / 58", "51 / 59", "48 / 61"],
        ["S3B MIXED (apron enforced) *", "212 / 235", "290 / 292", "275 / 293"],
        ["S4 SEMI-MIXED *", "215 / 66", "266 / 75", "255 / 77"],
        ["S5 DEDICATED-MEDIUM *", "216 / 160", "251 / 178", "254 / 189"],
    ],
)
para("Daily movements grow 455 → 491 (2030) → 505 (2035). The current AIP (S1) "
     "degrades steadily (326 → 562 s arrival holding), while the 16R-equipped "
     "dual-arrival scenarios (S2, S3A, S4) stay nearly flat — they absorb the "
     "growth. The pre-2025 single runway (S0) collapses (573 → 2620 s).")

figure("fig2_delay_vs_year_allday.png",
       "Figure 3. Average delay (dep/arr mean, seconds) versus forecast traffic "
       "growth, whole day. S0 climbs steeply; 16R-equipped dual-arrival "
       "scenarios stay near-flat.")

figure("fig2_delay_vs_year_peak.png",
       "Figure 4. Same growth view for the PEAK HOUR (09:00) only.")

# ---------------------------------------------------------------------------
# 5. KEY FINDINGS
# ---------------------------------------------------------------------------
h1("5. Key Findings")

h2("Finding 1 — The second runway is the decisive capacity gain")
para("The pre-2025 single runway (S0) averages ~10 min delay today and "
     "collapses under growth (~33–44 min by 2035). Every two-runway scenario "
     "is dramatically better, quantifying why the second runway was essential.")

h2("Finding 2 — Equipping 16R for arrivals is the next decisive step")
para("The current AIP (S1) keeps 16R departures-only because it has no approach "
     "aids. Equipping 16R and running dependent-staggered arrivals (S2) cuts "
     "arrival holding from 326 s to 57 s today, and holds that advantage under "
     "growth. This is the study's central, infrastructure-relevant result.")

h2("Finding 3 — Dependent-staggered is the regulation-faithful dual-arrival mode")
para("FUK cannot use independent simultaneous parallel approaches (210.6 m ≪ "
     "4,300 ft, AIM 5-4-15). It CAN use dependent staggered approaches with a "
     "1.5 NM diagonal (AIM 5-4-14(e)). S2 models exactly this and is the most "
     "regulation-faithful dual-arrival scenario; the earlier fully-serialized "
     "arrival model was over-conservative and has been replaced.")

h2("Finding 4 — The apron-side convention has a measurable, growing cost")
para("S3A and S3B isolate one variable: the apron-side runway assignment (AIP "
     "AD2.20 §1.3), a published default ATC may override 'in principle'. S3B "
     "enforces it; S3A relaxes it. Both obey the same hard constraints, so the "
     "gap between them is the cost of the convention: +166 s average departure "
     "delay today (212 − 46), widening under growth. Relaxing the convention is "
     "operationally legitimate (ATC exercising its override at scale).")

h2("Finding 5 — S4 and S5 are robust middle-ground options")
para("S4 SEMI-MIXED keeps arrival holding near 66–77 s across all years by "
     "overflowing arrivals onto 16R; S5 DEDICATED-MEDIUM reduces Heavy→Medium "
     "wake gaps, mirroring the Changi study's best scenario. Both require 16R "
     "equipped but give resilient capacity without the free-for-all of S3A.")

h2("Finding 6 — Model reproduces the official capacity picture")
para("Present-day peak demand (36/hr at 09:00) sits above the current single-"
     "runway benchmark (35/hr) but within the post-expansion two-runway "
     "benchmarks (38–40/hr) published by the Kyushu Regional Development Bureau "
     "— an independent validation of the model's assumptions.")

# ---------------------------------------------------------------------------
# 6. GROWTH ASSUMPTIONS
# ---------------------------------------------------------------------------
h1("6. Growth Assumptions (how 2030/2035 were built)")
para("Source: Kyushu Regional Development Bureau, Fukuoka Airport "
     "runway-expansion project re-evaluation, FY Reiwa-1 (2019). Official "
     "annual movement forecasts (fixed-wing, excludes helicopters):")
table(
    ["Year", "Official forecast (10k movements/yr)"],
    [["2017 (actual)", "17.1"], ["2025", "17.7"], ["2030", "17.8"], ["2035", "18.2"]],
)
para("Two modelling levers translate these annual totals into the simulation:")
bullet("Movement growth: each forecast year vs the current ~16.4 (10k/yr) "
       "capacity baseline. 2030 = 17.8/16.4 ≈ +8% movements; 2035 = 18.2/16.4 "
       "≈ +11%. The model adds that fraction of flights across the day.")
bullet("Medium-share uplift: growth is LCC-led (narrow-body = Medium), so some "
       "Heavies are reclassified as Medium, mirroring the Changi +5% "
       "assumption. 2030 = +5% medium share; 2035 = +7%.")
para("Official vs assumed: the annual totals (17.8, 18.2) are official. The "
     "16.4 baseline conversion, the within-day distribution of added flights, "
     "and the +5%/+7% medium-share figures are documented modelling "
     "assumptions, adjustable in docs/REFERENCES.md and the GROWTH table in "
     "fukuoka_bluesky_sim.py.", i=True)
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
numbered("AIP Japan, RJFF (Fukuoka) AD 2, effective 20 March 2025 — AD2.12 "
         "(runway physical characteristics; 210.6 m spacing; 16R Nil approach "
         "lighting), AD2.13 (declared distances), AD2.20 §1.1/§1.3 (local "
         "traffic regulations, apron-side runway relations), AD2.21 (noise), "
         "AD2.23 §2 (ILS). Japan Civil Aviation Bureau.")
numbered("Kyushu Regional Development Bureau — Fukuoka Airport "
         "runway-expansion project evaluation, FY Reiwa-1 (2019). Runway "
         "processing capacity 35 → 38 → 40 movements/hour; annual movement "
         "forecasts for 2025/2030/2035 (source of the growth assumptions, "
         "Section 6).")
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
