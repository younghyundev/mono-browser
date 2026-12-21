"""Process-tree CPU time for short macOS benchmark intervals."""
import subprocess
import time


def seconds(value):
    # macOS ps TIME is [[hours:]minutes:]seconds.hundredths.
    parts = value.split(":")
    if not 1 <= len(parts) <= 3:
        raise ValueError("Invalid CPU time")
    return sum(float(part) * 60**n for n, part in enumerate(reversed(parts)))


def snapshot(pid):
    output = subprocess.check_output(["ps", "-A", "-o", "pid=,ppid=,time="], text=True)
    now = time.monotonic()
    rows = [line.split() for line in output.splitlines()]
    members = {str(pid)}
    while True:
        children = {p for p, parent, _ in rows if parent in members}
        if children <= members:
            break
        members.update(children)
    times = {p: seconds(value) for p, _, value in rows if p in members}
    if str(pid) not in times or len(times) < 2:
        raise RuntimeError("Missing browser or helpers")
    return now, times


def percent(start, end):
    """100% means one CPU core. Reject mismatched processes."""
    a, first = start
    b, last = end
    if b <= a or not first or first.keys() != last.keys():
        raise ValueError("CPU sample window or process tree changed")
    delta = [last[p] - first[p] for p in first]
    if min(delta) < 0:
        raise ValueError("CPU clock moved backwards")
    return 100 * sum(delta) / (b - a)
