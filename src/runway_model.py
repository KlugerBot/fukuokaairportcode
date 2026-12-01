"""
Runway-capacity sequencing model for Fukuoka.

This is the analytical core (the equivalent of what AirTOp computed for the
Changi study): given a list of scheduled movements and a runway-assignment
policy, it sequences each movement onto a runway while respecting
wake-turbulence separation, and measures throughput, departure delay, and
arrival holding.

Why a dedicated model (and not raw BlueSky kinematics)? Runway CAPACITY is
governed by separation + runway-occupancy queueing, not by the exact 4D flight
path. Keeping that logic explicit here makes the numbers transparent and
testable; BlueSky is used in parallel to spawn the real aircraft (scenario
files) so the study is grounded in a real ATM simulator.

Key regulatory basis (see docs/REFERENCES.md):
  - Wake separation: ICAO Doc 4444 Ch.8 §8.7.4 Table 8-1 (config.WAKE_SEP_NM).
  - 211 m spacing < 762 m floor -> NO simultaneous dual-runway arrivals.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional
import config as C


def hhmm_to_sec(hhmm: str) -> int:
    """Convert 'HH:MM' into seconds since midnight."""
    h, m = hhmm.split(":")
    return int(h) * 3600 + int(m) * 60


def sec_to_hhmm(sec: float) -> str:
    """Convert seconds-since-midnight back to 'HH:MM' for readable output."""
    sec = int(sec)
    return f"{(sec // 3600) % 24:02d}:{(sec % 3600) // 60:02d}"


@dataclass
class Movement:
    """One scheduled runway movement (arrival or departure)."""
    flight_no: str
    kind: str                # "ARR" or "DEP"
    sector: str              # "DOM" or "INT"
    wake: str                # "H" or "M"
    sched_sec: int           # scheduled time at FUK (seconds since midnight)
    runway: Optional[str] = None   # assigned later by the policy
    actual_sec: Optional[float] = None  # time it actually gets the runway
    delay_s: float = 0.0     # actual - scheduled (departure delay / arrival hold)


def arrival_gap_seconds(lead_wake: str, follow_wake: str) -> float:
    """
    Minimum TIME gap between two successive ARRIVALS on the same runway.

    We take the required in-trail DISTANCE (wake matrix, NM) and divide by the
    follower's final-approach speed to get a time (the follower is the one that
    must stay behind). Also floored by runway occupancy time, since the runway
    must be clear before the next lands.
    """
    # distance minimum: wake-specific value if the pair has one, else baseline
    dist_nm = C.WAKE_SEP_NM.get((lead_wake, follow_wake), C.BASE_SEP_NM)
    spd_kt = C.APPROACH_SPEED_KT[follow_wake]          # follower closes at this speed
    time_from_distance = dist_nm / spd_kt * 3600.0      # NM / (NM/h) -> seconds
    # the runway must also be physically vacated between landings
    return max(time_from_distance, C.ROT_ARRIVAL_S)


def departure_gap_seconds(lead_wake: str, follow_wake: str) -> float:
    """Minimum TIME gap between two successive DEPARTURES on the same runway."""
    return C.DEP_SEP_S.get((lead_wake, follow_wake), C.DEP_SEP_DEFAULT_S)


class Runway:
    """Tracks when a runway next becomes free and the last mover's wake cat."""
    def __init__(self, name: str):
        self.name = name
        self.free_at = 0.0           # earliest time (s) the runway is available
        self.last_wake = None        # wake category of the last movement
        self.last_kind = None        # "ARR"/"DEP" of the last movement

    def earliest_slot(self, mv: Movement) -> float:
        """
        Earliest time this runway can take movement `mv`, given the gap required
        behind whatever used it last. The movement can't happen before its own
        scheduled time either.

        Arr/dep interleaving: when the type of movement switches (e.g. a
        departure after an arrival), real towers slot it into the natural gap
        rather than paying a fresh full separation. We model the switch as just
        the runway-occupancy time (ROT) of the PRECEDING mover -- the runway
        only needs to be physically clear -- which is the standard single-runway
        dependent behaviour.
        """
        if self.last_wake is None:
            gap = 0.0                                   # runway idle so far
        elif mv.kind == "ARR" and self.last_kind == "ARR":
            gap = arrival_gap_seconds(self.last_wake, mv.wake)   # wake in-trail
        elif mv.kind == "DEP" and self.last_kind == "DEP":
            gap = departure_gap_seconds(self.last_wake, mv.wake) # dep time sep
        else:
            # switching arr<->dep: only need the runway physically vacated (ROT),
            # already captured by self.free_at, so no extra separation gap.
            gap = 0.0
        # can't start before the runway is free (free_at already includes ROT),
        # nor before it is scheduled
        return max(self.free_at + gap, mv.sched_sec)

    def assign(self, mv: Movement, t: float):
        """Place movement `mv` on this runway at time `t` and advance its clock."""
        occ = C.ROT_ARRIVAL_S if mv.kind == "ARR" else C.ROT_DEPARTURE_S
        mv.runway = self.name
        mv.actual_sec = t
        mv.delay_s = t - mv.sched_sec                    # how much it slipped
        self.free_at = t + occ                           # runway busy for ROT
        self.last_wake = mv.wake
        self.last_kind = mv.kind


# ---------------------------------------------------------------------------
# Runway-assignment POLICIES. Each returns the runway a movement should use,
# or None to let the model pick the earliest-available runway.
# These encode the different scenarios (S0-S4).
# ---------------------------------------------------------------------------

def policy_single(mv: Movement, runways: Dict[str, Runway]) -> str:
    """S0 SINGLE: one physical runway handles everything."""
    return C.RWY_EAST


def policy_segregated(mv: Movement, runways: Dict[str, Runway]) -> str:
    """
    S1 SEGREGATED (as-built, AIP AD2.20 §1.3):
      - ALL arrivals -> east runway 16L/34R.
      - departures split by apron side (proxy = sector):
          domestic (east apron)  -> east 16L
          international (west apron) -> west 16R
    """
    if mv.kind == "ARR":
        return C.RWY_EAST                               # all arrivals land east
    return C.RWY_EAST if mv.sector == "DOM" else C.RWY_WEST


def policy_mixed(mv: Movement, runways: Dict[str, Runway]) -> Optional[str]:
    """
    S2 MIXED: both runways take both arrivals and departures; pick whichever is
    free first. NOTE: because 211 m forbids simultaneous arrivals, this is NOT a
    capacity win -- it is the experimental contrast case.
    """
    return None                                         # None => earliest-available


def policy_semi_mixed(mv: Movement, runways: Dict[str, Runway]) -> str:
    """
    S3 SEMI-MIXED (Changi 2c): arrivals default to east; west takes all
    departures plus arrival OVERFLOW when east is congested.
    """
    if mv.kind == "DEP":
        return C.RWY_WEST                               # all departures go west
    # arrival: send to west only if west would be free clearly sooner
    east_slot = runways[C.RWY_EAST].earliest_slot(mv)
    west_slot = runways[C.RWY_WEST].earliest_slot(mv)
    return C.RWY_WEST if west_slot + 1 < east_slot else C.RWY_EAST


def policy_dedicated_medium(mv: Movement, runways: Dict[str, Runway]) -> str:
    """
    S4 DEDICATED-MEDIUM (Changi 2f, dependent): dedicate the west runway to
    MEDIUM arrivals so that runway never has a Heavy->Medium (5 NM) gap -- only
    Medium->Medium (3 NM) -- raising its arrival rate. Heavies land east;
    departures use east (and west when idle).
    """
    if mv.kind == "ARR":
        return C.RWY_WEST if mv.wake == "M" else C.RWY_EAST
    return C.RWY_EAST                                   # departures east by default


POLICIES = {
    "S0_SINGLE": policy_single,
    "S1_SEGREGATED": policy_segregated,
    "S2_MIXED": policy_mixed,
    "S3_SEMI_MIXED": policy_semi_mixed,
    "S4_DEDICATED_MEDIUM": policy_dedicated_medium,
}


def simulate(movements: List[Movement], policy_name: str,
             single_runway: bool = False) -> Dict:
    """
    Run the sequencing model for one scenario.

    movements     : list of Movement (will be sorted by scheduled time).
    policy_name   : key into POLICIES.
    single_runway : if True, only the east runway exists (S0).

    Returns a results dict with per-movement outcomes and summary metrics.
    """
    policy = POLICIES[policy_name]
    # build the runway set for this scenario
    if single_runway:
        runways = {C.RWY_EAST: Runway(C.RWY_EAST)}
    else:
        runways = {C.RWY_EAST: Runway(C.RWY_EAST), C.RWY_WEST: Runway(C.RWY_WEST)}

    # process movements in scheduled-time order (first-come-first-served)
    for mv in sorted(movements, key=lambda m: m.sched_sec):
        choice = policy(mv, runways)                    # which runway does policy want?
        if choice is None:
            # earliest-available across all runways (S2 mixed)
            choice = min(runways, key=lambda r: runways[r].earliest_slot(mv))
        elif choice not in runways:
            # policy asked for west but we're single-runway -> fall back to east
            choice = C.RWY_EAST
        rwy = runways[choice]
        t = rwy.earliest_slot(mv)                       # when it actually gets the runway
        rwy.assign(mv, t)                               # commit the assignment

    return _summarise(movements, runways)


def _summarise(movements: List[Movement], runways: Dict[str, Runway]) -> Dict:
    """Compute Changi-style metrics from the completed movements."""
    arrs = [m for m in movements if m.kind == "ARR"]
    deps = [m for m in movements if m.kind == "DEP"]

    def avg(xs):
        return sum(xs) / len(xs) if xs else 0.0

    # per-hour THROUGHPUT actually achieved (when the runway was granted)
    per_hour = {}
    for m in movements:
        hh = int(m.actual_sec // 3600)
        per_hour[hh] = per_hour.get(hh, 0) + 1
    peak_hour = max(per_hour, key=per_hour.get) if per_hour else None

    # per-hour DEMAND (scheduled time) -- the honest "offered load" curve, so we
    # can tell real throughput from delayed-flight spillover into later hours.
    demand_hour = {}
    for m in movements:
        hh = int(m.sched_sec // 3600)
        demand_hour[hh] = demand_hour.get(hh, 0) + 1
    peak_demand_hour = max(demand_hour, key=demand_hour.get) if demand_hour else None

    # per-runway movement counts
    load = {name: sum(1 for m in movements if m.runway == name) for name in runways}

    return {
        "n_total": len(movements),
        "n_arr": len(arrs),
        "n_dep": len(deps),
        "avg_dep_delay_s": avg([m.delay_s for m in deps]),
        "avg_arr_hold_s": avg([m.delay_s for m in arrs]),
        "max_dep_delay_s": max([m.delay_s for m in deps], default=0.0),
        "max_arr_hold_s": max([m.delay_s for m in arrs], default=0.0),
        "per_hour": dict(sorted(per_hour.items())),
        "peak_hour": peak_hour,
        "peak_hour_count": per_hour.get(peak_hour, 0),
        "demand_hour": dict(sorted(demand_hour.items())),
        "peak_demand_hour": peak_demand_hour,
        "peak_demand_count": demand_hour.get(peak_demand_hour, 0),
        "runway_load": load,
        "movements": movements,
    }
