"""
Generate the findings Word document for the Fukuoka runway-capacity study.

Every number is READ FROM THE SIMULATION OUTPUT (no hand-typed results), so the
document stays correct when the data or model changes. Run order:
    python fukuoka_bluesky_sim.py --all --all-cases   # comparison + results CSVs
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
BASE = base_dir()
CASES = ["PRESENT", "FY2035_MID", "FY2035_HIGH"]
CASE_NAME = {"PRESENT": "Present (Dec 2026)", "FY2035_MID": "FY2035 Mid (223k/yr)",
             "FY2035_HIGH": "FY2035 High (240k/yr)"}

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
    S0: "One runway, all traffic. Historical 'before'.",
    S1: "Published mode today: 16L all arrivals + domestic deps; 16R international deps. "
        "International arrivals cross 16R to the west apron.",
    S2: "Both runways take arrivals (dependent staggered); deps by apron side.",
    S3A: "Both runways mixed, any flight either runway; cross-apron use pays runway crossings.",
    S3B: "Both runways mixed, apron rule kept (DOM→16L, INT→16R): no crossings.",
    S4: "Arrivals 16L (+overflow to 16R); all deps 16R, so domestic deps cross 16L.",
    S5: "Medium arrivals 16R, Heavy arrivals 16L; all deps 16L.",
}


def label(s):
    return NAME[s] + (" *" if s in EQUIP else "")


# ---------------------------------------------------------------------------
# Load simulation output
# ---------------------------------------------------------------------------
def _cmp_path(case):
    return os.path.join(BASE, f"comparison_all_scenarios_{case}.csv")


def _res_path(sc, case):
    return os.path.join(BASE, f"results_{sc}_{case}.csv")


def load_comparison():
    data = {}
    for c in CASES:
        p = _cmp_path(c)
        if not os.path.isfile(p):
            sys.exit(f"Missing {p}\nRun first:  python fukuoka_bluesky_sim.py --all --all-cases")
        data[c] = {r["scenario"]: r for r in csv.DictReader(open(p, encoding="utf-8"))}
    return data


def peak_delays(sc, case, hour):
    """(avg dep, avg arr) delay in s for flights SCHEDULED in the given hour."""
    dep, arr = [], []
    for r in csv.DictReader(open(_res_path(sc, case), encoding="utf-8")):
        if int(r["sched"].split(":")[0]) == hour:
            (dep if r["movement"] == "DEP" else arr).append(float(r["delay_s"]))
    avg = lambda xs: sum(xs) / len(xs) if xs else 0.0
    return avg(dep), avg(arr)


def load_sim():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "fukuoka_bluesky_sim.py")
    spec = importlib.util.spec_from_file_location("fuk_sim", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


D = load_comparison()
SIM = load_sim()
P, MID, HIGH = CASES


def v(c, s, k): return float(D[c][s][k])
def dep(c, s): return v(c, s, "avg_dep_delay_s")
def arr(c, s): return v(c, s, "avg_arr_hold_s")
def mean(c, s): return (dep(c, s) + arr(c, s)) / 2
def sec(x): return f"{x:.0f}"
def mn(x): return f"{x / 60:.1f}"


row0 = D[P][S0]
TOTAL = {c: int(D[c][S0]["total"]) for c in CASES}
N_ARR, N_DEP = int(row0["arrivals"]), int(row0["departures"])
PEAK_LBL, PEAK_N = row0["peak_demand_hour"], int(row0["peak_demand_count"])
PEAK_H = int(PEAK_LBL.split(":")[0])
PEAK_DEMAND = {c: int(D[c][S0]["peak_demand_count"]) for c in CASES}
PK = {s: peak_delays(s, P, PEAK_H) for s in ORDER}
APRON = {c: dep(c, S3B) - dep(c, S3A) for c in CASES}
SAT = {s: int(float(D[P][s]["saturation_mvts_hr"])) for s in ORDER}
PRES_FLIGHTS = SIM.load_flights(SIM.INPUT_CSV, P)
TYPES = {}
for f in PRES_FLIGHTS:
    TYPES[f["icao_type"]] = TYPES.get(f["icao_type"], 0) + 1
N_HEAVY = sum(1 for f in PRES_FLIGHTS if f["wake"] == "H")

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
sub.add_run("December 2026 schedule, seven runway scenarios (S0–S5), three demand "
            "cases (Present, FY2035 Mid, FY2035 High). Runway 16 (south flow).").italic = True
doc.add_paragraph()
para("Scope note: delays are queueing delay at the runway versus each flight's "
     "scheduled time, in seconds. Scenarios marked * land aircraft on 16R and are "
     "'16R-equipped' counterfactuals (16R has Nil approach lighting today). Full "
     "citations are in docs/REFERENCES.md.", i=True)

# ---------------------------------------------------------------------------
# 1. SCENARIO SET
# ---------------------------------------------------------------------------
h1("1. Scenario Set")
table(["Scenario", "What it is", "16R equip?"],
      [[NAME[s], WHAT[s], ("yes *" if s in EQUIP else ("n/a" if s == S0 else "no (as-equipped)"))]
       for s in ORDER])
para("Excluded by geometry: independent simultaneous parallel approaches need "
     "≥4,300 ft spacing; FUK has 210.6 m (691 ft).", i=True)

# ---------------------------------------------------------------------------
# 2. WHAT THE MODEL DOES
# ---------------------------------------------------------------------------
h1("2. Model")
bullet("Runway time and runway occupancy are tracked separately. Separations are "
       "threshold-to-threshold; the leader's ROT is a constraint inside the gap, "
       "never added to it. (The previous version added 60 s of ROT to every wake "
       "gap, which capped a runway at about 26 arrivals per hour.)")
bullet("The two runways are dependent for every pair type (210.6 m < 760 m): "
       f"{SIM.DIAGONAL_NM} NM diagonal between arrivals, full wake minima behind a "
       "Heavy on either runway, a departure–departure interval of "
       f"{SIM.CROSS_DEP_BASE_S} s across runways, and no simultaneous landing and "
       "take-off.")
bullet("Domestic aircraft using 16R and international aircraft using 16L cross the "
       f"other runway. Each crossing blocks that runway for {SIM.XING_BLOCK_S:.0f} s. "
       f"A cross-apron routing costs {SIM.TAXI_PENALTY_S:.0f} s of extra ground time "
       "with no wait, the crossing included, for arrivals and departures alike, plus "
       "any wait for a gap in the crossed runway. A departure reaches the hold-short "
       f"point, crosses ({SIM.XING_BLOCK_S:.0f} s), taxis {SIM.TAXI_AFTER_XING_S:.0f} s to "
       f"line up, and is at the runway {SIM.TAXI_PENALTY_S:.0f} s later than by the direct "
       "route. This routing time is logged as ground_extra_s for both arrivals and "
       "departures; delay_s is the runway queue only (airborne holding for arrivals, "
       "waiting at the runway for departures).")
bullet("Arrivals have priority: they are sequenced first, and departures use the "
       "gaps the arrival stream leaves.")
bullet("Aircraft types come from the flight file. Present-day mix: "
       + ", ".join(f"{t} {n}" for t, n in sorted(TYPES.items(), key=lambda x: -x[1]))
       + f" ({N_HEAVY} Heavy of {TOTAL[P]}). Types are inferred from published "
       "fleet data, not observed equipment.")
bullet("Arrival ROT by RECAT-EU group from ADS-B data (Pérez Maroto et al., 2026): "
       + ", ".join(f"{g} {m:.1f} s" for g, (m, _) in SIM.ROT_ARR_BY_RECAT_EU.items())
       + ". Departure occupancy from EUROCONTROL APD take-off distance and V2.")

# ---------------------------------------------------------------------------
# 3. VALIDATION
# ---------------------------------------------------------------------------
h1("3. Validation Against Official Hourly Capacity")
para("Saturation capacity is the number of movements the model serves in one hour "
     "when arrivals and departures are both queued (present fleet mix, runway 16):")
table(["Scenario", "Model saturation (mvts/hr)"],
      [[label(s), SAT[s]] for s in ORDER])
para(f"The model gives {SAT[S0]}/hr for the single runway and {SAT[S1]}/hr for the "
     f"current two-runway mode: an increase of {SAT[S1] - SAT[S0]}. The official "
     "declared values rose by 2 (38 → 40/hr) when 16R opened. Absolute model values "
     "are higher than the declared limits because the declared limits also cover "
     "runway 34 (visual circling approaches, about 30% of operations), weather and "
     "schedule buffers, which this deterministic runway-16 model does not include.")
_stp = os.path.join(BASE, f"comparison_study_{P}.csv")
if os.path.isfile(_stp):
    _st = {(r["scenario"], r["wake_scheme"], r["sequencing"]): r
           for r in csv.DictReader(open(_stp, encoding="utf-8"))}
    _cmb = [("legacy", "fcfs"), ("legacy", "cps"), ("wtg", "fcfs"), ("wtg", "cps")]
    para("Saturation capacity by wake scheme and sequencing (mvts/hr). Each value uses "
         "the same wake scheme and sequencing as the run it belongs to:")
    table(["Scenario"] + [f"{w} / {q.upper()}" for w, q in _cmb],
          [[label(s)] + [_st[(s, w, q)]["saturation_mvts_hr"] for w, q in _cmb] for s in ORDER])
    _best = max(((s, w, q) for s in ORDER for w, q in _cmb),
                key=lambda k: float(_st[k]["saturation_mvts_hr"]))
    para(f"Highest: {NAME[_best[0]]} with {_best[1]} wake and {_best[2].upper()} "
         f"({_st[_best]['saturation_mvts_hr']}/hr). CPS only reorders arrivals and minimises "
         "their total delay; under the 7-group matrix it packs arrivals tighter, which "
         "leaves fewer gaps for departures, so total saturation throughput can fall "
         "even though arrival throughput rises.")
figure("fig5_saturation_capacity.png",
       "Figure 1. Model saturation capacity versus official FUK hourly values.")

# ---------------------------------------------------------------------------
# 4. PRESENT-DAY RESULTS
# ---------------------------------------------------------------------------
h1(f"4. Present-Day Results (December 2026, {TOTAL[P]} movements)")
table(["Scenario", "Avg dep (s)", "Avg arr (s)", "P95 dep (s)", "P95 arr (s)",
       "Crossings", f"Peak {PEAK_LBL} dep / arr (s)"],
      [[label(s), sec(dep(P, s)), sec(arr(P, s)), D[P][s]["p95_dep_delay_s"],
        D[P][s]["p95_arr_hold_s"], D[P][s]["crossings"],
        f"{sec(PK[s][0])} / {sec(PK[s][1])}"] for s in ORDER])
para(f"Peak demand is {PEAK_N} movements/hour at {PEAK_LBL} ({N_ARR} arrivals and "
     f"{N_DEP} departures in the day). The current AIP (S1) averages "
     f"{sec(dep(P, S1))} s departure delay and {sec(arr(P, S1))} s arrival holding. "
     f"Landing on both runways (S2, 16R equipped) cuts arrival holding to "
     f"{sec(arr(P, S2))} s.")
figure("fig1_present_day_delays_allday.png",
       "Figure 2. Present-day average delay by scenario, whole operating day.")
figure("fig1_present_day_delays_peak.png",
       f"Figure 3. Same comparison for flights scheduled in the peak hour ({PEAK_LBL}).")

# ---------------------------------------------------------------------------
# 5. DEMAND CASES
# ---------------------------------------------------------------------------
h1("5. FY2035 Demand Cases")
para("Annual movements from the Fukuoka Airport Function Improvement Committee "
     "(secretariat forecast, 2025): 223,000 (mid) and 240,000 (high) in FY2035. "
     "Extra flights are added by stratified sampling (hour × movement × sector). "
     f"Daily movements: {TOTAL[P]} → {TOTAL[MID]} → {TOTAL[HIGH]}; busiest scheduled "
     f"hour: {PEAK_DEMAND[P]} → {PEAK_DEMAND[MID]} → {PEAK_DEMAND[HIGH]} movements.")
table(["Scenario"] + [f"{CASE_NAME[c]} dep/arr (s)" for c in CASES] + ["High: after 22:00"],
      [[label(s)] + [f"{sec(dep(c, s))} / {sec(arr(c, s))}" for c in CASES]
       + [D[HIGH][s]["curfew_breaches"]] for s in ORDER])
late = [s for s in ORDER if int(D[HIGH][s]["curfew_breaches"])]
para("Movements pushed past the 22:00 curfew in the high case: "
     + (", ".join(f"{NAME[s]} {D[HIGH][s]['curfew_breaches']} "
                  f"(ARR {D[HIGH][s]['curfew_arr']}, last {D[HIGH][s]['last_movement'][:5]})"
                  for s in late) if late else "none") + ".")
figure("fig2_delay_vs_demand_allday.png",
       "Figure 4. Average delay versus demand case, whole day.")
figure("fig4_hourly_grid_FY2035_HIGH.png",
       "Figure 5. Hourly demand versus served, all scenarios, FY2035 high case.", width_in=6.6)

# ---------------------------------------------------------------------------
# 6. APRON CONVENTION
# ---------------------------------------------------------------------------
h1("6. Cost of the Apron Convention (S3A vs S3B)")
para("S3A lets any flight use either runway but pays for every cross-apron use "
     f"with a runway crossing ({D[P][S3A]['crossings']} crossings today). S3B keeps "
     "the apron rule, so it needs no crossings. Average departure delay difference "
     "(S3B − S3A): " + ", ".join(f"{CASE_NAME[c]} {APRON[c]:+.0f} s" for c in CASES) + ".")
figure("fig3_apron_cost_allday.png", "Figure 6. S3A versus S3B average departure delay.")

# ---------------------------------------------------------------------------
# 6b. TIER 2: WAKE SCHEME, SEQUENCING, STOCHASTIC RISK (needs --study output)
# ---------------------------------------------------------------------------
def load_study(case):
    p = os.path.join(BASE, f"comparison_study_{case}.csv")
    if not os.path.isfile(p):
        return None
    return {(r["scenario"], r["wake_scheme"], r["sequencing"]): r
            for r in csv.DictReader(open(p, encoding="utf-8"))}


ST = {c: load_study(c) for c in CASES}
HAS_STUDY = all(ST.values())
if HAS_STUDY:
    def sv(c, s, w, q, k): return float(ST[c][(s, w, q)][k])
    REPS = ST[P][(S1, "legacy", "fcfs")]["mc_reps"]

    h1("6b. Wake Scheme, Sequencing and Stochastic Risk")
    para(f"Each combination was replicated {REPS} times. Every replication samples "
         "each flight's ROT (log-normal), its readiness versus schedule (sd "
         f"{SIM.ARR_READY_SD_S:.0f} s arrivals, {SIM.DEP_READY_SD_S:.0f} s departures) "
         f"and its threshold delivery error (pair sd {SIM.ARR_BUFFER_S:.0f} s). Delays "
         "below are Monte Carlo means and pooled 95th percentiles.")

    h2("Legacy ICAO vs ICAO 7-group (JCAB eWTS)")
    table(["Scenario", "Legacy arr / dep (s)", "eWTS arr / dep (s)",
           "Legacy GA %", "eWTS GA %"],
          [[label(s),
            f"{sv(HIGH, s, 'legacy', 'fcfs', 'mc_avg_arr_hold_s'):.0f} / {sv(HIGH, s, 'legacy', 'fcfs', 'mc_avg_dep_delay_s'):.0f}",
            f"{sv(HIGH, s, 'wtg', 'fcfs', 'mc_avg_arr_hold_s'):.0f} / {sv(HIGH, s, 'wtg', 'fcfs', 'mc_avg_dep_delay_s'):.0f}",
            f"{100 * sv(HIGH, s, 'legacy', 'fcfs', 'go_around_prob'):.2f}",
            f"{100 * sv(HIGH, s, 'wtg', 'fcfs', 'go_around_prob'):.2f}"] for s in ORDER])
    para("FY2035 high case, FCFS. The 7-group matrix lowers the spacing behind B-group "
         "aircraft (B789, A333: 3 NM behind B instead of 4, 4 NM for a D follower "
         "instead of 5). It also adds 1 NM for the ATR 42 (group G) behind a B738 or "
         "A320. Arrival holding falls in every scenario, but the tighter spacing "
         "raises the ROT-limited go-around probability, which is the effect Pérez "
         "Maroto et al. (2026) describe: when separations shrink, ROT becomes the "
         "binding constraint.")
    figure("fig6_wake_scheme_FY2035_HIGH.png",
           "Figure 7. Legacy versus 7-group wake separation, FY2035 high case.")

    h2("Constrained position shifting (CPS)")
    table(["Scenario", "FCFS arr (s)", "CPS arr (s)", "FCFS P95 arr (s)", "CPS P95 arr (s)"],
          [[label(s), f"{sv(HIGH, s, 'legacy', 'fcfs', 'mc_avg_arr_hold_s'):.0f}",
            f"{sv(HIGH, s, 'legacy', 'cps', 'mc_avg_arr_hold_s'):.0f}",
            f"{sv(HIGH, s, 'legacy', 'fcfs', 'mc_p95_arr_hold_s'):.0f}",
            f"{sv(HIGH, s, 'legacy', 'cps', 'mc_p95_arr_hold_s'):.0f}"] for s in ORDER])
    para(f"FY2035 high case, legacy wake, maximum position shift k = {SIM.CPS_K}. CPS "
         "reorders arrivals to reduce wake gaps (Balakrishnan & Chandran, 2010); the "
         "reordered schedule is kept only when it lowers total arrival delay. "
         "Departures are not reordered, so CPS mainly reduces arrival holding.")
    figure("fig7_cps_vs_fcfs_FY2035_HIGH.png", "Figure 8. CPS versus FCFS, FY2035 high case.")

    h2("95th-percentile delay and go-around risk")
    table(["Scenario"] + [f"{CASE_NAME[c]} P95 dep / arr (s)" for c in CASES],
          [[label(s)] + [f"{sv(c, s, 'legacy', 'fcfs', 'mc_p95_dep_delay_s'):.0f} / "
                         f"{sv(c, s, 'legacy', 'fcfs', 'mc_p95_arr_hold_s'):.0f}" for c in CASES]
           for s in ORDER])
    over = [s for s in ORDER if sv(HIGH, s, "legacy", "fcfs", "go_around_prob") > SIM.GA_LIMIT]
    para("Japan requires simultaneous runway occupancy below 0.5% of arrivals. In the "
         "FY2035 high case with legacy wake, scenarios above that limit: "
         + (", ".join(NAME[s] for s in over) if over else "none") + ". The single-runway-"
         "arrival scenarios carry the risk because every arrival lands on 16L behind "
         "another arrival.")
    figure("fig8_p95_delay.png", "Figure 9. 95th-percentile delay by demand case.")
    figure("fig9_go_around_risk.png", "Figure 10. ROT-limited go-around probability.")

    h2("22:00 curfew risk")
    table(["Scenario"] + [f"{CASE_NAME[c]}: days with breach / mean per day" for c in CASES],
          [[label(s)] + [f"{100 * sv(c, s, 'legacy', 'fcfs', 'curfew_rwy_prob'):.0f}% / "
                         f"{sv(c, s, 'legacy', 'fcfs', 'curfew_rwy_mean'):.1f}" for c in CASES]
           for s in ORDER])
    para("Runway-induced breaches only: the flight was ready before 22:00 and the runway "
         "queue pushed it past the curfew. Flights scheduled close to 22:00 that are "
         "themselves late are counted separately in the comparison CSV (curfew_prob, "
         "divert_prob for arrivals, which would have to divert).")
    figure("fig10_curfew_risk.png", "Figure 11. 22:00 curfew risk.")

# ---------------------------------------------------------------------------
# 6c. TIER 3: FUEL / CO2 AND CLOSED-LOOP BLUESKY VERIFICATION
# ---------------------------------------------------------------------------
HAS_CO2 = "co2_total_t" in D[P][S0] and D[P][S0]["co2_total_t"] != ""
if HAS_CO2:
    def co2(c, s, k="co2_total_t"): return float(D[c][s][k])
    h1("6c. Fuel Burn and CO2 from Delay")
    para("Fuel flow per type from OpenAP (Sun et al., 2020): airborne holding in level "
         f"flight at {SIM.HOLD_ALT_FT} ft and {SIM.HOLD_CAS_KT} kt CAS at "
         f"{SIM.LANDING_MASS_FRAC:.0%} of MTOW; ground delay at {SIM.IDLE_THRUST_FRAC:.0%} "
         "thrust (ICAO LTO idle/taxi). Cross-apron taxi and crossing time always burn "
         "fuel. The departure runway queue is counted with engines running, an upper "
         "bound: with TSAT/A-CDM most long delays are absorbed at the gate with engines "
         f"off, so the table also gives the total if only {SIM.GROUND_ENGINES_ON_LOW:.0%} of "
         "the queue is spent with engines running. CO2 = "
         f"{SIM.CO2_PER_KG_FUEL} kg per kg fuel. OpenAP has no turboprop model, so the "
         "ATR 42 uses the E145 as a proxy (overstates its fuel).")
    table(["Scenario"] + [f"{CASE_NAME[c]} air / ground t CO2 (total at "
                          f"{SIM.GROUND_ENGINES_ON_LOW:.0%})" for c in CASES],
          [[label(s)] + [f"{co2(c, s, 'co2_air_t'):.1f} / {co2(c, s, 'co2_ground_t'):.1f} "
                         f"({co2(c, s, 'co2_total_lo_t'):.0f})" for c in CASES] for s in ORDER])
    best_c = min(ORDER[1:], key=lambda s: co2(HIGH, s))
    para(f"Per day, deterministic, legacy wake, FCFS. In the FY2035 high case the current "
         f"AIP (S1) produces {co2(HIGH, S1):.0f} t CO2 from delay and the single runway "
         f"(S0) {co2(HIGH, S0):.0f} t; the lowest is {NAME[best_c]} at {co2(HIGH, best_c):.0f} t. "
         "With the departure queue fully engines-on, ground delay is the larger share "
         "in every scenario, because arrival priority moves the queue to departures. "
         f"At {SIM.GROUND_ENGINES_ON_LOW:.0%} engines-on it stays larger in "
         + f"{sum(1 for s in ORDER if co2(HIGH, s, 'co2_ground_lo_t') > co2(HIGH, s, 'co2_air_t'))}"
         f" of {len(ORDER)} scenarios; in the others airborne holding is the larger "
         "share. The ranking of scenarios by total CO2 is "
         + ("the same at both settings" if
            sorted(ORDER, key=lambda s: co2(HIGH, s)) == sorted(ORDER, key=lambda s: co2(HIGH, s, "co2_total_lo_t"))
            else "different at the two settings, so it depends on gate holding")
         + "; the absolute ground figure depends on how long aircraft are held at the gate.")
    figure("fig11_delay_co2.png", "Figure 12. CO2 from airborne holding and ground delay.")

VER_PATH = os.path.join(BASE, "bluesky_verification.csv")
if os.path.isfile(VER_PATH):
    VER = list(csv.DictReader(open(VER_PATH, encoding="utf-8")))
    h1("6d. Closed-Loop BlueSky Verification")
    para("Every optimised schedule (7-group wake + CPS, all scenarios and demand cases) "
         f"was flown in BlueSky. Arrivals spawn {SIM.ARR_SPAWN_NM:.0f} NM out on final at "
         "the time that makes them cross the threshold at their sequenced time; the "
         "spawn-to-threshold time is measured per type in BlueSky first. BlueSky's "
         "conflict detection ran with resolution off and a protected zone of "
         f"{SIM.DIAGONAL_NM - SIM.BS_ZONE_MARGIN_NM:.2f} NM, and the distance of every "
         "arrival pair was checked against its applicable minimum at every second.")
    table(["Case", "Scenario", "Arrivals flown", "LoS pairs", "Min same-rwy (NM)",
           "Min cross-rwy (NM)", "Infringements", "Threshold time error max (s)"],
          [[r["case"], NAME[r["scenario"]], f"{r['bs_arrivals_flown']}/{r['bs_arrivals']}",
            r["bs_los_pairs_arr"], r["bs_min_same_nm"],
            ("–" if r["bs_min_cross_nm"] in ("", "nan") else r["bs_min_cross_nm"]),
            r["bs_infringements"], r["bs_thr_time_max_s"]] for r in VER])
    tot_los = sum(int(r["bs_los_pairs_arr"]) for r in VER)
    tot_inf = sum(int(r["bs_infringements"]) for r in VER)
    para(f"Result: {tot_los} losses of separation and {tot_inf} infringements across "
         f"{len(VER)} runs. The first version of this check found two infringements "
         "(cross-runway pairs at 1.25 NM where a faster aircraft led a slower one): the "
         "threshold-only spacing formula ignored that such pairs are closest where the "
         "follower joins the final approach. The spacing model now uses the opening-case "
         f"formula over a {SIM.COMMON_PATH_NM:.0f} NM common approach, and all results in "
         "this document use it.")
    clamp = sorted({x for r in VER for x in r.get("bs_speed_clamped", "").split(",") if x})
    if clamp:
        cl_pairs = sum(int(r.get("bs_clamped_pairs") or 0) for r in VER)
        cl_inf = sum(int(r.get("bs_infringements_clamped") or 0) for r in VER)
        cl_m = [float(r["bs_min_margin_clamped_nm"]) for r in VER
                if r.get("bs_min_margin_clamped_nm") not in (None, "", "nan")]
        all_m = [float(r["bs_min_margin_nm"]) for r in VER
                 if r.get("bs_min_margin_nm") not in (None, "", "nan")]
        para("Limitation: BlueSky's performance model will not fly some types as slowly as "
             "their Vat (" + ", ".join(clamp) + "). Their threshold timing is still exact "
             "because the spawn time is measured in BlueSky, but in BlueSky they fly the "
             "6 NM final faster than the runway model assumes, so pairs involving them are "
             "the ones most likely to show an infringement. They are therefore reported "
             f"separately: {cl_pairs} such pairs across all runs, {cl_inf} infringements, "
             f"smallest margin over the applicable minimum "
             f"{min(cl_m) if cl_m else float('nan'):.2f} NM (all pairs: "
             f"{min(all_m) if all_m else float('nan'):.2f} NM).", i=True)
    figure("fig12_bluesky_verification.png", "Figure 13. Closed-loop BlueSky verification.")

# ---------------------------------------------------------------------------
# 7. KEY FINDINGS
# ---------------------------------------------------------------------------
h1("7. Key Findings")
best = min(ORDER[1:], key=lambda s: mean(HIGH, s))
para(f"1. In the FY2035 high case the single runway (S0) averages "
     f"{mn(dep(HIGH, S0))} min departure delay; the current AIP (S1) "
     f"{mn(dep(HIGH, S1))} min.")
para(f"2. Landing on 16R (S2) cuts present arrival holding from {sec(arr(P, S1))} s "
     f"to {sec(arr(P, S2))} s, and high-case departure delay from "
     f"{mn(dep(HIGH, S1))} to {mn(dep(HIGH, S2))} min.")
para(f"3. The lowest high-case mean delay is {NAME[best]} "
     f"({sec(mean(HIGH, best))} s).")
para("4. Policies that route many flights to the far-side runway (S4, S5) pay for "
     "it in crossings and departure delay: " + ", ".join(
         f"{NAME[s]} {D[HIGH][s]['crossings']} crossings, {mn(dep(HIGH, s))} min avg dep"
         for s in (S4, S5)) + " in the high case.")
if HAS_STUDY:
    a_l = sv(HIGH, S1, "legacy", "fcfs", "mc_avg_arr_hold_s")
    a_w = sv(HIGH, S1, "wtg", "fcfs", "mc_avg_arr_hold_s")
    a_2 = sv(HIGH, S2, "legacy", "fcfs", "mc_avg_arr_hold_s")
    g_w = 100 * sv(HIGH, S1, "wtg", "fcfs", "go_around_prob")
    g_2 = 100 * sv(HIGH, S2, "legacy", "fcfs", "go_around_prob")
    para(f"5. Procedural vs infrastructure: with today's runway use (S1), eWTS cuts "
         f"high-case arrival holding from {a_l:.0f} s to {a_w:.0f} s but raises the "
         f"go-around probability to {g_w:.2f}%. Equipping 16R (S2, legacy wake) gives "
         f"{a_2:.0f} s with {g_2:.2f}%, because arrivals alternate between runways and "
         "the same-runway gap stays long.")

# ---------------------------------------------------------------------------
# 8. ASSUMPTIONS
# ---------------------------------------------------------------------------
h1("8. Parameters: Sourced vs Assumed")
table(["Parameter", "Value", "Basis"],
      [["Legacy wake minima", "ICAO Table 8-1", "ICAO Doc 4444"],
       ["Minimum radar separation", f"{SIM.MRS_NM} NM", "RJTT practice (Sekine et al., 2021)"],
       ["Spacing buffer on final", f"{SIM.ARR_BUFFER_S:.0f} s", "IAT sigma, no metering (Sekine et al., 2021)"],
       ["CSPR diagonal", f"{SIM.DIAGONAL_NM} NM", "FAA JO 7110.308D / AIM 5-4-14"],
       ["Arrival ROT", "log-normal by RECAT-EU group", "Pérez Maroto et al. (2026)"],
       ["Departure occupancy", "2 × TOD / V2", "EUROCONTROL APD (derived)"],
       ["Dep–dep, same runway", f"{SIM.DEP_BASE_S} s", "Assumption (previous FUK model)"],
       ["Dep–dep, across CSPR", f"{SIM.CROSS_DEP_BASE_S} s", "ICAO WTG guidance reference value"],
       ["Arrival ≥ 2 NM out at departure roll", f"{SIM.ARR_AFTER_DEP_NM} NM", "Assumption"],
       ["Crossing block / cross-apron ground time (no wait)",
        f"{SIM.XING_BLOCK_S:.0f} s / {SIM.TAXI_PENALTY_S:.0f} s incl. crossing", "Assumption"],
       ["7-group wake minima", "ICAO WTG matrices", "ICAO PANS-ATM / JCAB eWTS"],
       ["Readiness jitter sd (arr / dep)", f"{SIM.ARR_READY_SD_S:.0f} s / {SIM.DEP_READY_SD_S:.0f} s", "Assumption"],
       ["Go-around limit", f"{SIM.GA_LIMIT:.1%} of arrivals", "Japan criterion (Sekine et al., 2021)"],
       ["CPS max shift", f"k = {SIM.CPS_K}", "Balakrishnan & Chandran (2010)"],
       ["Common final approach (opening case)", f"{SIM.COMMON_PATH_NM:.0f} NM", "Assumption (Blumstein, 1959 model)"],
       ["Holding level / speed / mass", f"{SIM.HOLD_ALT_FT} ft / {SIM.HOLD_CAS_KT} kt / {SIM.LANDING_MASS_FRAC:.0%} MTOW", "Assumption"],
       ["Ground fuel", f"{SIM.IDLE_THRUST_FRAC:.0%} thrust; departure queue engines-on "
        f"{SIM.GROUND_ENGINES_ON_FRAC:.0%} (upper bound), sensitivity {SIM.GROUND_ENGINES_ON_LOW:.0%}",
        "ICAO LTO idle; OpenAP; assumption"],
       ["Demand", "175k / 223k / 240k per year", "Fukuoka committee, 2025"]])

# ---------------------------------------------------------------------------
# 9. REFERENCES
# ---------------------------------------------------------------------------
h1("9. References")
for ref in [
    "Tee, Y. Y. & Zhong, Z. W. (2018). Modelling and simulation studies of the runway "
    "capacity of Changi Airport. The Aeronautical Journal, 122(1253), 1022–1037.",
    "ICAO Doc 4444, PANS-ATM, Chapter 8 (wake turbulence separation minima).",
    "FAA Order JO 7110.308D, Simultaneous Dependent Approaches to Closely Spaced "
    "Parallel Runways (2022); FAA AIM 5-4-14 / 5-4-15.",
    "Pérez Maroto, M. et al. (2026). Analysis of the Relationship Between Runway "
    "Occupancy Time (ROT) and Aircraft Separation on Final Approach. Aerospace, 13(1), "
    "56. doi:10.3390/aerospace13010056",
    "Sekine, K., Kato, F., Kageyama, K. & Itoh, E. (2021). Data-Driven Simulation for "
    "Evaluating the Impact of Lower Arrival Aircraft Separation on Available Airspace "
    "and Runway Capacity at Tokyo International Airport. Aerospace, 8(6), 165.",
    "EUROCONTROL Aircraft Performance Database (contentzone.eurocontrol.int/aircraftperformance).",
    "ICAO (2023). ICAO Wake Turbulence Groups. APAC eWTS Webinar, 27 June 2023 "
    "(7-group distance and time minima, PANS-ATM since November 2020).",
    "JCAB (2023). eWTS Implementation in Japan. APAC eWTS Webinar; and ICAO ATM/SG/10 "
    "WP/25 (2022), Enhanced Wake Turbulence Separation in Japan.",
    "Balakrishnan, H. & Chandran, B. G. (2010). Algorithms for Scheduling Runway "
    "Operations Under Constrained Position Shifting. Operations Research, 58(6), 1650–1665.",
    "Sun, J., Hoekstra, J. M. & Ellerbroek, J. (2020). OpenAP: An Open-Source Aircraft "
    "Performance Model for Air Transportation Studies and Simulations. Aerospace, 7(8), "
    "104. doi:10.3390/aerospace7080104",
    "Hoekstra, J. M. & Ellerbroek, J. (2016). BlueSky ATC Simulator Project: an Open Data "
    "and Open Source Approach. 7th International Conference on Research in Air "
    "Transportation (ICRAT).",
    "Blumstein, A. (1959). The Landing Capacity of a Runway. Operations Research, 7(6), "
    "752–763 (opening/closing-case inter-arrival times).",
    "福岡空港機能向上等検討委員会 (2025-11-11), material as presented to the Fukuoka City "
    "Council special committee, 2026-01-28 (FY2035 demand 22.3 / 24.0 万回).",
    "MLIT, 福岡空港の機能向上に係る技術的検討委員会 (2026), mlit.go.jp/koku/koku_tk5_000201.html.",
    "AIP Japan, RJFF AD 2 (effective 20 March 2025).",
]:
    numbered(ref)

doc.save(OUT)
print(f"Wrote {OUT}")
