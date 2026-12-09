"""
Generate the Word presentation document for the Fukuoka runway-capacity study.

Covers: current FUK profile & operational procedures, the Changi paper and how
its scenarios map to FUK, our scenario set and research logic, methodology,
and the regulatory references. Values come from the AIP, the FUK capacity
reports, and ICAO/FAA regulations (see docs/REFERENCES.md).

Run:  .venv/bin/python src/make_presentation_doc.py
Out:  output/Fukuoka_Runway_Capacity_Study.docx
"""

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from paths import out                   # base-dir-aware output path
from flight_data import build_flights   # Dec 2026 timetable (for live counts)
from aircraft_types import assign_type  # wake classifier (for live mix %)

_SCHED = build_flights(include_cancelled=False, daily_only=False)
_DAILY = build_flights(include_cancelled=False, daily_only=True)
_HEAVY_PCT = round(100 * sum(assign_type(f.flight_no, f.sector, f.iata)[1] == "H"
                             for f in _DAILY) / len(_DAILY))

OUT = out("Fukuoka_Runway_Capacity_Study.docx")

doc = Document()

# ---- base styles ----------------------------------------------------------
normal = doc.styles["Normal"]
normal.font.name = "Calibri"
normal.font.size = Pt(11)


def h1(text):
    p = doc.add_heading(text, level=1)
    return p


def h2(text):
    return doc.add_heading(text, level=2)


def para(text, bold=False, italic=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    return p


def bullet(text):
    return doc.add_paragraph(text, style="List Bullet")


def numbered(text):
    return doc.add_paragraph(text, style="List Number")


def table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Light Grid Accent 1"
    for i, htext in enumerate(headers):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(htext)
        run.bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    return t


# ===========================================================================
# TITLE
# ===========================================================================
title = doc.add_heading("Modelling and Simulation of Runway Capacity at "
                        "Fukuoka Airport (RJFF)", level=0)
sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = sub.add_run("A BlueSky-based replication and extension of Tee & Zhong (2018), "
                "“Modelling and simulation studies of the runway capacity of Changi Airport”")
r.italic = True
meta = doc.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run("Fukuoka Airport dual close-parallel runway configuration "
             "(effective 20 March 2025) · Schedule basis: December 2026")

doc.add_paragraph()
para("Scope note: every operational rule, separation value, and capacity "
     "benchmark in this document is sourced from the Fukuoka AIP, official "
     "Japanese capacity reports, or ICAO/FAA regulations. Source paragraphs "
     "are listed in Section 7 (References).", italic=True)

doc.add_page_break()

# ===========================================================================
# 1. CURRENT FUK PROFILE
# ===========================================================================
h1("1. Current Fukuoka Airport Profile")

para("Fukuoka Airport (IATA: FUK, ICAO: RJFF) is a national-managed airport on "
     "Kyushu, about 3 km east of Hakata Station, connected to the city centre "
     "by subway in under 10 minutes. It is the fourth-busiest passenger airport "
     "in Japan and, historically, the busiest single-runway airport in the "
     "country. Because it sits inside a dense urban area, it operates under a "
     "strict night curfew and has long-standing noise constraints.")

h2("1.1 Infrastructure (AIP AD 2.12, effective 20 March 2025)")
para("Fukuoka now operates TWO parallel runways following the opening of the "
     "second runway in March 2025:")
table(
    ["Runway", "Dimensions", "True bearing", "Side / role"],
    [
        ["16L / 34R", "2,800 × 60 m", "150.24° / 330.24°", "East (original runway)"],
        ["16R / 34L", "2,500 × 60 m", "150.24° / 330.24°", "West (new 2nd runway)"],
    ],
)
para("Runway centre-line spacing, computed directly from the AIP AD2.12 "
     "threshold coordinates, is 211 m. The two thresholds are side-by-side "
     "(about 1 m along-track offset), i.e. effectively not staggered. This "
     "211 m figure is the single most important geometric fact in the study "
     "(see Section 3).")

h2("1.2 Operating constraints")
bullet("Operating hours 07:00–22:00 JST; no take-off or landing 2200–0700 JST "
       "(AIP AD2.20 §1.1). Curfew violations have historically been a local "
       "grievance.")
bullet("Dense residential surroundings → noise-abatement procedures: steepest "
       "climb on departure; delayed-flap / reduced-flap approaches to 34; "
       "reverse-thrust limited to idle 1900–0700 JST (AIP AD2.21).")
bullet("Traffic mix is LCC-heavy (domestic + international), with trunk routes "
       "to Tokyo/Osaka/Sapporo/Okinawa carrying the widebody metal.")

h2("1.3 Capacity benchmarks (official Japanese figures)")
table(
    ["Stage", "Annual capacity", "Hourly equivalent"],
    [
        ["Current (pre-expansion)", "164,000 /yr", "~35 /hr"],
        ["After parallel-taxiway doubling", "176,000 /yr", "38 /hr"],
        ["After 2nd runway", "188,000 /yr", "40 /hr"],
        ["PI-report representative value", "145,000 /yr", "32 /hr"],
    ],
)
para("These are the yardsticks against which our simulated throughput will be "
     "sanity-checked.")

# ===========================================================================
# 2. OPERATIONAL PROCEDURES
# ===========================================================================
h1("2. Fukuoka Runway Operational Procedures (AIP AD2.20 §1.3)")

para("Crucially, Fukuoka does NOT segregate its runways by domestic/"
     "international, and does NOT run a clean ‘one runway arrivals, one runway "
     "departures’ split. The published rule keys off the apron side:")

numbered("Runway 16L/34R (east): used by departures from the EAST apron in "
         "principle, AND by ALL arrivals in principle.")
numbered("Runway 16R/34L (west): used by departures from the WEST apron in "
         "principle.")
numbered("16L/R is preferentially used when the tailwind component is 10 kt or "
         "less (noise abatement, flow over the sea).")
numbered("16L/R: RNP or LOC (instrument) approach primarily applied. "
         "34L/R: visual primarily, RNP/LOC when visual not available.")

para("In plain terms: almost all landings go to the east runway (16L/34R); the "
     "west runway (16R/34L) principally handles west-apron departures. Because "
     "the domestic terminals are on the east side and the international terminal "
     "is on the west side, the apron split maps closely onto a sector split, "
     "which we use as a modelling proxy (domestic ≈ east → 16L/34R; "
     "international ≈ west → 16R/34L).")

# ===========================================================================
# 3. THE GEOMETRY CONSTRAINT
# ===========================================================================
h1("3. The Decisive Constraint: 211 m Spacing")

para("Whether the two runways can be used simultaneously for arrivals depends "
     "entirely on their spacing. The regulatory thresholds are:")
table(
    ["Operation", "Required centre-line spacing", "Source"],
    [
        ["Independent parallel approaches", "≥ 1,035 m (3,400 ft)", "ICAO Doc 9643 (SOIR)"],
        ["Independent close-parallel (PRM)", "762–1,310 m (2,500–4,300 ft)", "SKYbrary / FAA PRM"],
        ["Dependent parallel approaches (diagonal)", "≥ 2,500 ft (762 m)", "FAA AIM; ICAO Doc 9643"],
        ["FUK actual spacing", "211 m (≈ 692 ft)", "Computed from AIP AD2.12"],
    ],
)
para("At 211 m, Fukuoka is below even the 762 m / 2,500 ft floor for ANY "
     "simultaneous dual-runway arrivals — independent OR dependent. This is "
     "exactly why the AIP routes all arrivals to a single runway. Consequences "
     "for the model:")
bullet("Independent-runway scenarios (the Changi 2d/2e family) are physically "
       "impossible at FUK and are excluded.")
bullet("Simultaneous dual-runway landings are NOT credited. Arrivals are "
       "modelled in-trail on one arrival runway; the second runway’s capacity "
       "value is parallel DEPARTURE throughput.")
bullet("Capacity gains must therefore come from smarter dependent-mode "
       "scheduling (segregating arrivals vs departures, or dedicating a runway "
       "to Medium arrivals to cut wake gaps) — precisely the Changi scenarios "
       "that do NOT rely on independence.")

# ===========================================================================
# 4. THE CHANGI PAPER AND HOW IT MAPS TO FUK
# ===========================================================================
h1("4. The Changi Study and Its Mapping to Fukuoka")

para("Tee & Zhong (2018) used the fast-time simulator AirTOp to test eight "
     "runway operating scenarios at Changi (two 2015 baseline, six 2020 "
     "future). Their key levers were: segregated vs mixed vs semi-mixed "
     "operations; dependent vs independent runways; and a runway dedicated to "
     "medium-aircraft arrivals. Their headline finding was that a dedicated "
     "medium-arrival runway and segregated operation were the most beneficial, "
     "because they minimise wake-turbulence separation and arrival holding.")

para("Changi’s two runways are 1.64 km apart (independent-capable). Fukuoka’s "
     "are 211 m apart (dependent only). The table below ports each Changi "
     "scenario to FUK:")
table(
    ["Changi scenario", "Idea", "Applicable to FUK?"],
    [
        ["1a Segregated parallel", "1 rwy arr, 1 rwy dep (dependent)", "YES — matches FUK’s real AIP mode"],
        ["1b Mixed parallel", "both rwys mixed (dependent)", "YES — experimental alternative"],
        ["2a/2b Future traffic", "1a/1b re-run with growth", "YES"],
        ["2c Semi-mixed", "1 rwy arrivals; other rwy deps + overflow arr", "YES — strong candidate for FUK"],
        ["2d Mixed independent", "both rwys independent", "NO — needs ≥762 m; FUK is 211 m"],
        ["2e Semi-mixed independent", "independent variant", "NO — same reason"],
        ["2f Dedicated medium-arrival rwy", "cut wake gaps on one rwy", "PARTIAL — concept ports under DEPENDENT ops only"],
    ],
)

# ===========================================================================
# 5. OUR SCENARIOS AND RESEARCH LOGIC
# ===========================================================================
h1("5. Our Scenario Set and Research Logic")

para("Research question: Fukuoka’s second runway is already built but too close "
     "for independent operation. Given that constraint, which runway-operating "
     "strategy maximises the number of movements the airport can serve in the "
     "peak period — and can we beat the ‘as-built’ segregated mode? We "
     "replicate only the Changi scenarios that are permitted by regulation and "
     "possible by geometry.")

table(
    ["Our name", "Changi origin", "What it tests"],
    [
        ["S0 — SINGLE", "pre-2025 baseline", "One runway (16/34), all traffic. The ‘before’."],
        ["S1 — SEGREGATED (as-built)", "1a", "AIP reality: arrivals→16L/34R; west deps→16R/34L."],
        ["S2A — MIXED (apron relaxed)", "1b", "Both runways mixed, apron-side convention lifted: any flight may use either runway (earliest-available). The operational-improvement ceiling."],
        ["S2B — MIXED (apron enforced)", "1b", "Both runways mixed, apron-side convention kept (current practice): east-apron (domestic)→16L/34R, west-apron (intl)→16R/34L, arrivals and departures."],
        ["S3 — SEMI-MIXED", "2c", "Arrivals→16L/34R; 16R/34L takes all deps + overflow arrivals."],
        ["S4 — DEDICATED-MEDIUM", "2f (dependent)", "One runway dedicated to Medium arrivals to reduce wake gaps."],
    ],
)
para("S2A and S2B are a matched pair: the same MIXED operation under two "
     "runway-assignment policies. The difference between them isolates the "
     "delay cost of the apron-side convention. The convention is a published "
     "default, not a hard safety rule — AIP AD2.20 §1.3 assigns runways ‘in "
     "principle unless otherwise required by ATC’ — so S2A (relaxing it) is a "
     "legitimate operational alternative, not a regulatory breach.", italic=True)
para("Excluded by design (geometry/regulation): the independent-runway "
     "scenarios 2d and 2e, because 211 m < 762 m.", italic=True)

para("Each scenario is run at three traffic levels: PRESENT (December 2026 "
     "schedule) and two FUTURE-GROWTH years (2030 and 2035), which raise both "
     "the movement count and the Medium-aircraft share, mirroring Changi’s +5% "
     "medium assumption and anchored to Fukuoka’s official Kyushu Regional "
     "Development Bureau 2030/2035 demand forecasts.")

para("Logic of the result: FUK cannot land on both runways at once, so a hard "
     "serialized-arrival constraint applies in every scenario (arrivals never "
     "coincide across the 211 m pair). What distinguishes the scenarios is the "
     "runway-assignment policy for departures and for spreading the arrival "
     "load. The two MIXED cases bracket the outcome: S2A (apron relaxed) gives "
     "the lowest delays — the ceiling achievable if runway assignment were "
     "fully flexible — while S2B (apron enforced) behaves close to the as-built "
     "S1, because enforcing the apron split on both arrivals and departures "
     "largely reproduces segregated operation. The gap between S2A and S2B is "
     "the cost of the apron convention, and it widens as traffic grows. The "
     "SEMI-MIXED (S3) and DEDICATED-MEDIUM (S4) scenarios are the realisable "
     "middle ground: S3 holds arrival delay lowest under growth by overflowing "
     "arrivals onto the west runway, and S4 minimises Heavy→Medium wake gaps — "
     "consistent with the Changi conclusion, but reached under Fukuoka’s "
     "tighter geometry.")

# ===========================================================================
# 6. METHODOLOGY
# ===========================================================================
h1("6. Methodology")

h2("6.1 Simulator")
para("BlueSky (TU Delft open-source ATM simulator) replaces the commercial "
     "AirTOp used by Changi. BlueSky is Python-based, scriptable, and "
     "headless-capable, so scenarios can be generated and run reproducibly. "
     "Each scenario is expressed as a native BlueSky scenario (.scn) file plus "
     "a thin Python runner that executes it and logs per-flight results.")

h2("6.2 Flight data")
para("The December 2026 Fukuoka timetable (2026/12/01–31, as of 2026/11/26; "
     "domestic + international) was transcribed into a structured dataset "
     f"({len(_SCHED)} scheduled movements; {len(_DAILY)} daily-operating after "
     "removing cancelled/date-restricted services). Same-airline flights that "
     "alternate by weekday and together run every day are merged into one "
     "daily movement with a combined callsign (e.g. MM160/MM162), which is "
     "also used in BlueSky. Each flight is one "
     "movement at FUK: a departure uses its FUK departure time; an arrival uses "
     "its FUK arrival time.")

h2("6.3 Aircraft types and wake categories")
para("The timetable lists no aircraft types, so types are assigned by a "
     "documented fleet-based heuristic grounded in published fleet facts "
     "(e.g. ANA/JAL fly widebody 777/787/A350 on the Haneda trunk; Skymark/"
     "StarFlyer/Peach/Jetstar/Spring are all narrowbody; FDA/IBEX fly regional "
     "jets). Narrow-body = MEDIUM; wide-body = HEAVY. FUK December 2026 has no "
     "A380 (SUPER) and no scheduled LIGHT traffic. The resulting mix is about "
     f"{100 - _HEAVY_PCT}% Medium / {_HEAVY_PCT}% Heavy.")

h2("6.4 Separation rules")
para("Arrivals are modelled as instrument approaches to the preferential "
     "runway 16, spaced in-trail by the ICAO distance-based wake-turbulence "
     "minima (Doc 4444 PANS-ATM, Ch.8 §8.7.4, Table 8-1):")
table(
    ["Leading \\ Following", "HEAVY", "MEDIUM"],
    [
        ["HEAVY", "4 NM", "5 NM"],
        ["MEDIUM", "3 NM (baseline)", "3 NM (baseline)"],
    ],
)
para("No wake-specific minimum applies between Medium pairs beyond the baseline "
     "terminal radar separation (3 NM). Because 211 m forbids simultaneous "
     "dual-runway arrivals, arrivals share a single arrival runway; the second "
     "runway is credited only for parallel departures.")

h2("6.5 Scenario build order")
numbered("Phase A — Data layer (flight dataset, aircraft/wake classifier, "
         "combined CSV). [complete]")
numbered("Phase B — Core BlueSky engine + ONLY S1 (SEGREGATED). Run, then "
         "sanity-check against the 35–40/hr benchmark. Review gate.")
numbered("Phase C — Extend the same engine to S0, S2A, S2B, S3, S4; add the "
         "hard serialized-arrival constraint and the 2030/2035 growth years.")
numbered("Phase D — Analysis: peak-hour throughput achieved vs scheduled, "
         "average departure delay, average arrival holding, per-runway load; "
         "present vs future; before vs after.")
numbered("Phase E — Deliver via feature branch + pull request.")

h2("6.6 Metrics (mirroring Changi Tables 3, Figs 5–6)")
bullet("Movements completed within the peak hour (throughput).")
bullet("Average runway departure delay.")
bullet("Average arrival holding duration.")
bullet("Per-runway movement load.")

# ===========================================================================
# 7. REFERENCES
# ===========================================================================
h1("7. References")

para("Journal paper replicated", bold=True)
numbered("Tee, Y. Y. & Zhong, Z. W. (2018). Modelling and simulation studies "
         "of the runway capacity of Changi Airport. The Aeronautical Journal, "
         "122(1253), 1022–1037. doi:10.1017/aer.2018.48")

para("Regulations and standards", bold=True)
numbered("ICAO Doc 4444, Procedures for Air Navigation Services — Air Traffic "
         "Management (PANS-ATM), Chapter 8 (ATS Surveillance Services), §8.7.3 "
         "/ §8.7.4 and Table 8-1 (distance-based wake-turbulence separation "
         "minima); Figures 8-1A/8-1B (SUPER category).")
numbered("ICAO Doc 9643, Manual on Simultaneous Operations on Parallel or "
         "Near-Parallel Instrument Runways (SOIR) — parallel-runway operating "
         "modes and the 1,035 m independent-approach spacing. "
         "store.icao.int/en/manual-on-simultaneous-operations-or-parallel-or-"
         "near-parallel-instrument-runways-soir-doc-9643")
numbered("FAA Aeronautical Information Manual (AIM) — dependent parallel "
         "approaches, 1.0 NM diagonal separation for runway centrelines "
         "2,500–3,600 ft apart.")
numbered("ICAO/FAA APAC capacity-assessment material — airport-capacity model "
         "treating ‘parallel runways separated by less than 760 m (2,500 ft)’ "
         "as a distinct category (APAC 2025 Capacity Assessment Workshop, FAA "
         "airport-capacity model). icao.int")
numbered("SKYbrary Aviation Safety — Parallel Runway Operation; Simultaneous "
         "Approaches to Parallel Runways; Precision Runway Monitor (PRM) "
         "System. skybrary.aero")

para("Official Fukuoka Airport documents", bold=True)
numbered("AIP Japan, RJFF (Fukuoka) AD 2, effective 20 March 2025 — AD2.12 "
         "(runway physical characteristics; 16L/34R 2,800 m, 16R/34L 2,500 m), "
         "AD2.13 (declared distances), AD2.20 §1.1/§1.3 (local traffic "
         "regulations, runway relations), AD2.21 (noise abatement), AD2.23 §2 "
         "(ILS). Japan Civil Aviation Bureau.")
numbered("Kyushu Regional Development Bureau — Fukuoka Airport "
         "runway-expansion project evaluation, FY Reiwa-1 (2019) "
         "(福岡空港 滑走路増設事業, 事業評価監視委員会). Runway processing "
         "capacity 35 → 38 → 40 movements/hour; annual movement forecasts for "
         "2025/2030/2035.")
numbered("Fukuoka Airport PI Report, Steps 1–2 "
         "(福岡空港の総合的な調査 パブリック・インボルブメント) — "
         "representative 32/hr runway processing capacity and peak-hour "
         "definitions.")
numbered("‘Fukuoka Airport (FUK) Capacity Analysis 2015’, Japan Civil Aviation "
         "Bureau — single-runway peak-day traffic analysis (summers 2012–2014) "
         "and the 210 m close-parallel second-runway plan.")

para("")
para("Full reference detail, URLs, and the computed 211 m spacing derivation "
     "are in docs/REFERENCES.md in the project repository.", italic=True)

doc.save(OUT)
print(f"Wrote {OUT}")
