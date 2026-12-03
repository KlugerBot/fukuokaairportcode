"""
Fukuoka (RJFF) -- headless BlueSky runner.

SIDE EXPERIMENT (not part of the capacity model). Loads the native .scn built
by fuk_bluesky_scn.py and runs it in the REAL BlueSky simulator, letting
BlueSky's own flight model fly every aircraft. Reports simple traffic stats
(peak concurrent aircraft, total spawned).

Why inject commands manually instead of BlueSky's `IC` loader? In a detached
headless loop BlueSky's wall-clock scheduler for `IC` does not fire reliably,
so we parse the timestamps ourselves and push each command onto the stack when
the sim clock reaches it. This is the same approach the bundled batch tools use
and is fully deterministic.

Requires:  pip install "bluesky-simulator[full]"

Run:
    python fuk_bluesky_run.py                       # auto-builds + runs scn
    python fuk_bluesky_run.py --scn fuk_june2023.scn
    python fuk_bluesky_run.py --step 10             # coarser 10 s steps (faster)
"""

import os
import re
import io
import sys
import argparse
import contextlib

_HERE = os.path.dirname(os.path.abspath(__file__))
# BlueSky wants a writable working dir under $HOME; keep it inside the project
# so it works on sandboxed / read-only setups (harmless on your own machine).
os.environ.setdefault("HOME", os.path.dirname(_HERE))

_LINE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?\s*>\s*(.*)$")


def parse_scn(path):
    """Parse a .scn into a time-sorted list of (seconds, command)."""
    cmds = []
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = _LINE.match(line)
            if not m:
                continue
            h, mn, s, cmd = m.groups()
            cmds.append((int(h) * 3600 + int(mn) * 60 + int(s), cmd))
    cmds.sort(key=lambda x: x[0])
    return cmds


def run(scn_path, step_dt=5, verbose=True):
    """Replay the scenario headlessly in BlueSky; return peak concurrent a/c."""
    import bluesky as bs
    bs.init(mode="sim", detached=True)                      # headless, no Qt GUI
    from bluesky import stack, sim, traf

    stack.stack("OP")                                       # put sim in OP state
    stack.stack(f"DT {step_dt}")

    cmds = parse_scn(scn_path)
    if not cmds:
        print(f"[BlueSky] no timed commands in {scn_path}")
        return 0

    end_t = cmds[-1][0] + 300                               # run 5 min past last
    i = max_seen = t = 0
    total_created = 0
    seen_ids = set()

    # suppress BlueSky's internal timing chatter on stderr
    with contextlib.redirect_stderr(io.StringIO()):
        while t <= end_t:
            while i < len(cmds) and cmds[i][0] <= t:
                stack.stack(cmds[i][1])
                i += 1
            sim.step()
            max_seen = max(max_seen, traf.ntraf)
            for acid in traf.id:
                if acid not in seen_ids:
                    seen_ids.add(acid)
                    total_created += 1
            t += step_dt

    if verbose:
        print(f"[BlueSky] scenario       : {scn_path}")
        print(f"[BlueSky] commands injected: {len(cmds)}")
        print(f"[BlueSky] aircraft spawned : {total_created}")
        print(f"[BlueSky] peak concurrent  : {max_seen}")
    return max_seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scn", default=os.path.join(_HERE, "fuk_june2023.scn"))
    ap.add_argument("--step", type=int, default=5, help="sim seconds per step")
    args = ap.parse_args()

    # auto-build the scenario if it isn't there yet
    if not os.path.isfile(args.scn):
        print(f"[BlueSky] {args.scn} not found -- building it first.")
        import subprocess
        subprocess.run([sys.executable,
                        os.path.join(_HERE, "fuk_bluesky_scn.py"),
                        "--out", args.scn], check=True)

    run(args.scn, step_dt=args.step)


if __name__ == "__main__":
    main()
