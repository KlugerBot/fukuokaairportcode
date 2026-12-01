"""
Headless BlueSky runner (deterministic, VSCode/Colab-safe).

BlueSky's built-in `IC` scenario loader relies on wall-clock scheduling that
does not fire reliably in a detached/headless loop. So instead we parse the
.scn ourselves and inject each timed command into the stack exactly when the
sim clock reaches its timestamp. This is fully deterministic and behaves the
same on any machine.

BlueSky writes a working directory under $HOME; we point HOME at the project so
it works on read-only/sandboxed systems. On your own machine this is harmless.
"""

import os
import re

_PROJECT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("HOME", _PROJECT)

# matches "HH:MM:SS.ss>COMMAND..." scenario lines
_LINE = re.compile(r"^(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?\s*>\s*(.*)$")


def _parse_scn(scn_path):
    """Return a time-sorted list of (seconds, command) from a .scn file."""
    cmds = []
    with open(scn_path) as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):       # skip blanks/comments
                continue
            m = _LINE.match(line)
            if not m:
                continue
            h, mn, s, cmd = m.groups()
            t = int(h) * 3600 + int(mn) * 60 + int(s)   # timestamp -> seconds
            cmds.append((t, cmd))
    cmds.sort(key=lambda x: x[0])                       # execute in time order
    return cmds


def run_headless(scn_path, step_dt=5, verbose=True):
    """
    Execute a .scn headlessly by injecting its commands at their timestamps.

    step_dt : sim seconds advanced per iteration (coarse is fine for a
              throughput check; 5 s keeps it fast while still spawning traffic).

    Returns the peak number of concurrently-tracked aircraft.
    """
    import bluesky as bs
    bs.init(mode="sim", detached=True)                  # headless, no Qt GUI
    from bluesky import stack, sim, traf

    stack.stack("OP")                                   # put sim in operating state
    stack.stack(f"DT {step_dt}")                        # sim timestep

    cmds = _parse_scn(scn_path)
    if not cmds:
        if verbose:
            print(f"[BlueSky] no timed commands found in {scn_path}")
        return 0

    end_t = cmds[-1][0] + 300                            # run 5 min past last cmd
    i = 0
    max_seen = 0
    t = 0
    while t <= end_t:
        # inject every command whose timestamp has been reached
        while i < len(cmds) and cmds[i][0] <= t:
            stack.stack(cmds[i][1])
            i += 1
        sim.step()                                       # advance the sim
        max_seen = max(max_seen, traf.ntraf)
        t += step_dt

    if verbose:
        print(f"[BlueSky] scenario executed: {scn_path}")
        print(f"[BlueSky] timed commands injected: {len(cmds)}")
        print(f"[BlueSky] peak concurrent aircraft: {max_seen}")
    return max_seen


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "../output/S1_SEGREGATED.scn"
    run_headless(path)
