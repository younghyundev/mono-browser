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


def breakdown(start, end, browser_pid):
    """Attribute process-tree CPU without retaining page or command-line data."""
    percent(start, end)
    a, first = start
    b, last = end
    root = str(browser_pid)
    if root not in first:
        raise ValueError("Missing browser process")
    try:
        table = subprocess.check_output(
            ["ps", "-ww", "-p", ",".join(first), "-o", "pid=,stat=,command="], text=True)
    except subprocess.CalledProcessError as exc:
        raise RuntimeError("Cannot inspect CPU sample processes") from exc
    groups = {}
    for line in table.splitlines():
        fields = line.split()
        if not fields or fields[0] not in first:
            continue
        if len(fields) < 3 or fields[1].startswith("Z"):
            raise RuntimeError("Process exited before CPU attribution")
        pid = fields[0]
        kind = next((v[7:] for v in fields if v.startswith("--type=")), None)
        group = "main" if pid == root else kind if kind in ("renderer", "gpu-process") else "other"
        groups[pid] = group
    if groups.keys() != first.keys():
        raise RuntimeError("Process disappeared before CPU attribution")
    totals = dict.fromkeys(("main", "renderer", "gpu-process", "other"), 0.0)
    for pid, group in groups.items():
        totals[group] += 100 * (last[pid] - first[pid]) / (b - a)
    return totals
