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
     "threshold coordinates, is 210.6 m (≈ 691 ft). This spacing figure — and "
     "the fact that 16R currently has Nil approach lighting — are the two most "
     "important facts in the study (see Section 3).")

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
        ["After 2nd runway (current slot limit)", "188,000 /yr", "40 /hr"],
        ["Advanced approach procedures (MLIT target)", "211,000–240,000 /yr", "45 /hr"],
        ["PI-report representative value", "145,000 /yr", "32 /hr"],
    ],
)
para("The 45/hr target comes from the runway-expansion environmental assessment "
     "and was requested for early realisation by the Fukuoka Airport Function "
     "Improvement Committee on 11 November 2025; MLIT set up a technical review "
     "committee in September 2026. The committee's FY2035 demand forecast is "
     "223,000 (mid) and 240,000 (high) movements per year, and summer 2025 slot "
     "requests exceeded 40/hr by a wide margin in some hours. These are the "
     "yardsticks against which our simulated throughput is checked.")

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
h1("3. The Decisive Constraint: 210.6 m Spacing")

para("What the two runways can and cannot do for arrivals depends entirely on "
     "their 210.6 m spacing. The regulatory thresholds (FAA AIM Ch.5 §4) are:")
table(
    ["Operation", "Required centre-line spacing", "Source"],
    [
        ["Independent simultaneous parallel approaches", "≥ 4,300 ft (1,310 m)", "FAA AIM 5-4-15"],
        ["Dependent parallel, 1.0 NM diagonal stagger", "2,500–3,600 ft", "FAA AIM 5-4-14(c)"],
        ["Dependent parallel, 1.5 NM diagonal stagger", "< 2,500 ft (when authorized)", "FAA AIM 5-4-14(e)"],
        ["FUK actual spacing", "210.6 m (≈ 691 ft)", "Computed from AIP AD2.12"],
    ],
)
para("At 210.6 m, Fukuoka is far below the 4,300 ft floor for INDEPENDENT "
     "simultaneous parallel approaches (AIM 5-4-15), so those are excluded. "
     "However, AIM 5-4-14(e) explicitly PERMITS DEPENDENT STAGGERED parallel "
     "approaches to runways spaced under 2,500 ft, using a 1.5 NM diagonal and "
     "glideslope descent for wake mitigation, when specifically authorized. So "
     "dual-runway arrivals ARE regulation-legal — provided they are staggered, "
     "not simultaneous, and 16R is suitably equipped. Consequences for the "
     "model:")
bullet("Independent-runway scenarios (the Changi 2d/2e family) require ≥4,300 ft "
       "and are physically impossible at FUK — excluded.")
bullet("Dependent STAGGERED dual-runway arrivals ARE credited, modelled with a "
       "1.5 NM diagonal across 16L/16R (an arrival on one runway must be ≥1.5 NM "
       "behind the last arrival on the other). This replaces the earlier, "
       "over-conservative ‘single serialized arrival runway’ assumption.")
bullet("A further constraint is EQUIPMENT: 16R currently has Nil approach "
       "lighting, so as-equipped it is departures-only (the current AIP mode). "
       "Scenarios that land on 16R are ‘16R-equipped’ counterfactuals that "
       "quantify the benefit of installing approach aids on 16R.")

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
     "are 210.6 m apart — far too close for independent operation, but "
     "dependent STAGGERED parallel arrivals are permitted (FAA AIM 5-4-14(e), "
     "1.5 NM diagonal, when authorized and 16R is equipped). The table below "
     "ports each Changi scenario to FUK:")
table(
    ["Changi scenario", "Idea", "Applicable to FUK?"],
    [
        ["1a Segregated parallel", "1 rwy arr, 1 rwy dep (dependent)", "YES — modellable"],
        ["1b Mixed parallel", "both rwys mixed (dependent, staggered)", "YES — dependent staggered, 16R-equipped"],
        ["2a/2b Future traffic", "1a/1b re-run with growth", "YES"],
        ["2c Semi-mixed", "1 rwy arrivals; other rwy deps + overflow arr", "YES — the current FUK AIP mode (as-equipped)"],
        ["2d Mixed independent", "both rwys independent", "NO — needs ≥4,300 ft (AIM 5-4-15); FUK is 210.6 m"],
        ["2e Semi-mixed independent", "independent variant", "NO — same reason"],
        ["2f Dedicated medium-arrival rwy", "cut wake gaps on one rwy", "YES — under DEPENDENT staggered ops, 16R-equipped"],
    ],
)

# ===========================================================================
# 5. OUR SCENARIOS AND RESEARCH LOGIC
# ===========================================================================
h1("5. Our Scenario Set and Research Logic")

para("Research question: Fukuoka’s second runway is already built but too close "
     "for independent operation, AND 16R currently has Nil approach lighting "
     "(departures-only). Given those constraints, which runway-operating "
     "strategy maximises the movements the airport can serve in the peak period "
     "— and how much would equipping 16R for arrivals buy? We replicate only "
     "the Changi scenarios permitted by regulation and geometry.")

table(
    ["Our name", "Changi origin", "What it tests"],
    [
        ["S0 — SINGLE (pre-2025)", "baseline", "One runway (16/34), all traffic. Historical ‘before’."],
        ["S1 — CURRENT AIP (semi-mixed)", "2c", "Published mode today (as-equipped): 16L all arrivals + east-apron deps; 16R west-apron deps only (Nil lighting → no arrivals)."],
        ["S2 — DEPENDENT-STAGGERED *", "1b", "Both runways take arrivals as a dependent staggered stream (1.5 NM diagonal, AIM 5-4-14(e)); deps by apron side. Regulation-faithful dual-arrival case."],
        ["S3A — MIXED (apron relaxed) *", "1b", "Both runways mixed, apron convention lifted: any flight may use either runway. Operational-improvement ceiling."],
        ["S3B — MIXED (apron enforced) *", "1b", "Both runways mixed, apron convention kept: east-apron (DOM)→16L, west-apron (INT)→16R, arrivals and departures."],
        ["S4 — SEMI-MIXED *", "2c", "Arrivals→16L; 16R takes all deps + overflow arrivals."],
        ["S5 — DEDICATED-MEDIUM *", "2f (dependent)", "16R dedicated to Medium arrivals to reduce wake gaps."],
    ],
)
para("Scenarios marked * put arrivals on 16R and are ‘16R-EQUIPPED’ "
     "counterfactuals: they are legal under AIM 5-4-14 only if 16R is fitted "
     "with an approach-aid system in the future (it currently has Nil approach "
     "lighting). Their value is to QUANTIFY the capacity benefit of equipping "
     "16R — i.e. they build the case for that infrastructure upgrade.", italic=True)
para("S3A and S3B are a matched pair isolating the delay cost of the apron-side "
     "convention. The convention is a published default, not a hard safety rule "
     "— AIP AD2.20 §1.3 assigns runways ‘in principle unless otherwise required "
     "by ATC’ — so relaxing it (S3A) is a legitimate operational alternative, "
     "not a regulatory breach.", italic=True)
para("Excluded by design (geometry/regulation): the independent-runway "
     "scenarios 2d/2e, because 210.6 m is far below the 4,300 ft required for "
     "independent simultaneous parallel approaches (AIM 5-4-15).", italic=True)

para("Each scenario is run at three demand cases: PRESENT (December 2026 "
     "schedule, 480 movements/day, about 175,000/yr), FY2035 MID (223,000/yr) "
     "and FY2035 HIGH (240,000/yr), the 2025 forecasts of the Fukuoka Airport "
     "Function Improvement Committee. Extra flights are drawn by stratified "
     "sampling (hour × movement × sector), so each hour keeps its own fleet mix "
     "and the daily shape is preserved.")

para("Logic of the result: FUK cannot use independent simultaneous parallel "
     "arrivals (210.6 m ≪ 4,300 ft), but it CAN use dependent STAGGERED "
     "arrivals with a 1.5 NM diagonal (AIM 5-4-14(e)). The current AIP (S1) "
     "keeps 16R departures-only because it lacks approach aids; equipping 16R "
     "and running dependent-staggered arrivals (S2) sharply cuts arrival "
     "holding — the study’s central, infrastructure-relevant finding. The two "
     "MIXED cases bracket the dual-arrival outcome: S3A (apron relaxed) gives "
     "the lowest delays (the flexible ceiling); S3B (apron enforced) is higher, "
     "and the S3A-vs-S3B gap is the cost of the apron convention, which widens "
     "with traffic. S4 SEMI-MIXED and S5 DEDICATED-MEDIUM are the robust "
     "middle ground — consistent with the Changi conclusion, reached under "
     "Fukuoka’s tighter geometry.")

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
para("The timetable lists no aircraft types, so an ICAO type designator is "
     "assigned to every flight by documented rules grounded in published fleet "
     "facts (e.g. ANA/JAL widebodies on the Haneda trunk; Skymark/StarFlyer/"
     "Peach/Jetstar/Spring all narrowbody; FDA/IBEX/ORC regional types). The "
     "type is stored in the flight file (icao_type column), and the simulation "
     "looks up each type's legacy wake category, approach speed (Vat), take-off "
     "distance, V2 and RECAT-EU group from the EUROCONTROL Aircraft Performance "
     "Database. The types are inferred, not observed. The resulting mix is about "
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
     "terminal radar separation (3 NM). FUK’s 210.6 m spacing forbids "
     "INDEPENDENT simultaneous parallel arrivals (AIM 5-4-15 requires 4,300 ft), "
     "but PERMITS DEPENDENT STAGGERED parallel arrivals (AIM 5-4-14(e)) with a "
     "diagonal separation of at least 1.5 NM when authorized and 16R is "
     "suitably equipped. Dual-runway arrival scenarios therefore model arrivals "
     "on 16L and 16R as a dependent staggered stream: an arrival on one runway "
     "must be at least 1.5 NM (in time, via approach speed) behind the most "
     "recent arrival on the OTHER runway, while normal in-trail wake separation "
     "still applies WITHIN each runway. This replaces the earlier, "
     "over-conservative ‘single fully-serialized arrival stream’ model. As "
     "currently equipped, 16R has Nil approach lighting and takes departures "
     "only (scenario S1); the dependent-staggered arrival scenarios are "
     "‘16R-equipped’ counterfactuals.")
para("Because the runways are closer than 760 m, every pair type is coupled "
     "across them, not only arrival pairs:")
bullet("Arrival–arrival: 1.5 NM diagonal, and the full in-trail wake minimum "
       "behind a Heavy on either runway (close parallels count as one runway "
       "for wake).")
bullet("Departure–departure: the departure wake minimum behind a Heavy, "
       "otherwise 60 s.")
bullet("Arrival–departure: no simultaneous landing and take-off (MLIT / Fukuoka "
       "committee). A departure rolls only after the arrival has vacated, and "
       "the next arrival must still be at least 2 NM out when a departure starts "
       "its roll.")
para("Separations are measured threshold to threshold. The leader's runway "
     "occupancy time (ROT) is a constraint inside each gap, not an addition to "
     "it. Arrival ROT follows the log-normal distributions measured from ADS-B "
     "data by RECAT-EU group (Pérez Maroto et al., 2026); departure occupancy is "
     "derived from the APD take-off distance and V2.")

h2("6.5 Runway crossings and arrival priority")
para("The domestic apron lies east of 16L and the international apron west of "
     "16R. A domestic flight using 16R, or an international flight using 16L, "
     "crosses the other runway. Each crossing blocks the crossed runway for 40 s. "
     "With no wait, a cross-apron routing costs 60 s of extra ground time, the "
     "crossing included, for arrivals and departures alike (a departure reaches "
     "the hold-short point, crosses in 40 s and taxis 20 s to line up); any wait "
     "for a gap in the crossed runway comes on top. This routing time is logged "
     "separately (ground_extra_s) from the runway queue delay (delay_s), so "
     "arrival and departure delays are comparable. Arrivals are sequenced first (they cannot hold "
     "on the ground); runway crossings and departures are then fitted into the "
     "gaps without moving any arrival.")

h2("6.6 Metrics (mirroring Changi Tables 3, Figs 5–6, extended)")
bullet("Movements completed within the peak hour (throughput) and saturation "
       "capacity, checked against the official 35/38/40/45 per hour values.")
bullet("Average and 95th-percentile runway departure delay.")
bullet("Average and 95th-percentile arrival holding.")
bullet("Per-runway movement load and number of runway crossings.")
bullet("Movements pushed past the 22:00 curfew: deterministic count, share of "
       "Monte Carlo days with a runway-induced breach, and arrivals after 22:00 "
       "(diversion candidates).")
bullet("ROT-limited go-around probability, against Japan's 0.5% limit.")

h2("6.7 Research extensions")
para("Three extensions go beyond the Changi method:")
bullet("Wake scheme: the legacy ICAO 3-class matrix is compared with the ICAO "
       "7-group wake turbulence groups (WTG), which JCAB has used as eWTS at "
       "Haneda and Narita since November 2020. Groups are assigned from MTOM and "
       "wing span (B789/A333 = B, B763 = C, B738/A320 = D, E170/CRJ7 = F, ATR 42 = G). "
       "This tests whether a procedural change can rival equipping 16R.")
bullet("Monte Carlo: each replication samples every flight's ROT from its "
       "log-normal distribution, its readiness versus schedule, and its threshold "
       "delivery error (pair sd 18 s, Sekine et al. 2021). Results are mean and "
       "95th-percentile delay, curfew risk and the probability that an arrival "
       "reaches the threshold before the previous arrival has vacated.")
bullet("Sequencing: first-come-first-served is compared with constrained position "
       "shifting (CPS, maximum shift k = 2), solved by dynamic programming over "
       "positions following Balakrishnan & Chandran (2010). The CPS order is "
       "re-timed by the same runway engine, so all close-parallel constraints "
       "still hold, and FCFS is kept whenever it is better.")

h2("6.8 Sustainability KPIs and closed-loop BlueSky verification")
bullet("Fuel and CO2: OpenAP (Sun et al., 2020) fuel flow per type for airborne "
       "holding (level flight at 8,000 ft, 210 kt CAS, 75% of MTOW) and for ground "
       "time at 7% thrust (ICAO LTO idle/taxi). Cross-apron taxi and crossing "
       "time always burn fuel; the departure runway queue is counted with "
       "engines running (upper bound) and, as a sensitivity, with only 30% of it "
       "engines-on (gate holding under TSAT/A-CDM). CO2 = 3.16 kg per kg of fuel.")
bullet("BlueSky replay: arrivals spawn 6 NM out on final at the time that makes "
       "them cross the threshold at their sequenced time (the flight time is "
       "measured per type in BlueSky), and are deleted at touch-down; departures "
       "are deleted 5 minutes after take-off.")
bullet("Verification: BlueSky conflict detection (ASAS on, resolution off, "
       "1.45 NM protected zone) plus a per-second check of every arrival pair "
       "against its applicable minimum. The check found that the threshold-only "
       "spacing formula let fast-leader/slow-follower pairs come too close further "
       "out, so the model now uses the opening-case formula (Blumstein, 1959) "
       "over a 6 NM common approach.")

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
numbered("FAA Aeronautical Information Manual (AIM), 12 Oct 2017 — §5-4-14 "
         "Parallel ILS Approaches (Dependent): 1.0 NM diagonal for centrelines "
         "2,500–3,600 ft apart, and §5-4-14(e) STAGGERED dependent approaches "
         "to runways spaced <2,500 ft apart with 1.5 NM diagonal (the case that "
         "applies to FUK's 210.6 m spacing); §5-4-15 Simultaneous Independent "
         "approaches require ≥4,300 ft and are therefore excluded.")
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
numbered("Fukuoka Airport Function Improvement Committee "
         "(福岡空港機能向上等検討委員会), 1st meeting 11 Nov 2025; material as "
         "presented to the Fukuoka City Council, 28 Jan 2026 — FY2035 demand "
         "22.3万回 (mid) / 24.0万回 (high); 45/hr target; summer 2025 slot requests.")
numbered("MLIT — 福岡空港の機能向上に係る技術的検討委員会 (technical review "
         "committee, 2026). mlit.go.jp/koku/koku_tk5_000201.html")
numbered("Pérez Maroto, M., Serrano-Mira, L., Ayra, E. S., Pérez-Castán, J. A., "
         "Gómez Arnaldo, C. & Pérez Sanz, L. (2026). Analysis of the Relationship "
         "Between Runway Occupancy Time (ROT) and Aircraft Separation on Final "
         "Approach as a Constraint on Runway Capacity Under High-Demand "
         "Operations. Aerospace, 13(1), 56. doi:10.3390/aerospace13010056")
numbered("Sekine, K., Kato, F., Kageyama, K. & Itoh, E. (2021). Data-Driven "
         "Simulation for Evaluating the Impact of Lower Arrival Aircraft "
         "Separation on Available Airspace and Runway Capacity at Tokyo "
         "International Airport. Aerospace, 8(6), 165.")
numbered("FAA Order JO 7110.308D, Simultaneous Dependent Approaches to Closely "
         "Spaced Parallel Runways (2022).")
numbered("EUROCONTROL Aircraft Performance Database — Vat, V2, take-off "
         "distance, MTOW, wing span and RECAT-EU group per type.")
numbered("ICAO (2023). ICAO Wake Turbulence Groups (WTG). APAC eWTS Webinar, "
         "27 June 2023 — 7-group distance (arrival) and time (departure) minima.")
numbered("JCAB (2023). eWTS Implementation in Japan. APAC eWTS Webinar; ICAO "
         "ATM/SG/10 WP/25 (2022), Enhanced Wake Turbulence Separation in Japan.")
numbered("Balakrishnan, H. & Chandran, B. G. (2010). Algorithms for Scheduling "
         "Runway Operations Under Constrained Position Shifting. Operations "
         "Research, 58(6), 1650–1665.")
numbered("Sun, J., Hoekstra, J. M. & Ellerbroek, J. (2020). OpenAP: An Open-Source "
         "Aircraft Performance Model for Air Transportation Studies and "
         "Simulations. Aerospace, 7(8), 104. doi:10.3390/aerospace7080104")
numbered("Hoekstra, J. M. & Ellerbroek, J. (2016). BlueSky ATC Simulator Project: "
         "an Open Data and Open Source Approach. 7th ICRAT.")
numbered("Blumstein, A. (1959). The Landing Capacity of a Runway. Operations "
         "Research, 7(6), 752–763.")
numbered("Fukuoka Airport PI Report, Steps 1–2 "
         "(福岡空港の総合的な調査 パブリック・インボルブメント) — "
         "representative 32/hr runway processing capacity and peak-hour "
         "definitions.")
numbered("‘Fukuoka Airport (FUK) Capacity Analysis 2015’, Japan Civil Aviation "
         "Bureau — single-runway peak-day traffic analysis (summers 2012–2014) "
         "and the 210 m close-parallel second-runway plan.")

para("")
para("Full reference detail, URLs, the computed 210.6 m spacing derivation, and "
     "the dependent-parallel (AIM 5-4-14) basis are in docs/REFERENCES.md in "
     "the project repository.", italic=True)

doc.save(OUT)
print(f"Wrote {OUT}")
