"""Count CPU samples below a selected frame without exporting source or URLs."""


def coverage(profile, offset_ms, gaps, target):
    """Use half-open gaps in ms and a (scriptId, lineNumber, columnNumber) key.

    offset_ms is the profile start minus the observation mark, in milliseconds.
    Each sample counts once even for recursive calls. Caller keys stay local.
    """
    gaps = tuple(gaps)
    frames = {}
    parents = {}
    for node in profile["nodes"]:
        frame = node["callFrame"]
        frames[node["id"]] = (frame["scriptId"], frame["lineNumber"], frame["columnNumber"])
        for child in node.get("children", []):
            parents[child] = node["id"]
    if target not in frames.values() or target[0] in ('', '0') or min(target[1:]) < 0:
        raise ValueError("Select a script frame in this profile")

    rows = [dict(total=0, direct=0, inclusive=0, callers={}) for _ in gaps]
    micros = 0
    for leaf, dt in zip(profile["samples"], profile["timeDeltas"], strict=True):
        micros += dt
        at = offset_ms + micros / 1000
        for (start, end), row in zip(gaps, rows):
            if not start <= at < end:
                continue
            row["total"] += 1
            row["direct"] += frames[leaf] == target
            node = leaf
            seen = set()
            while node is not None:
                if node in seen:
                    raise ValueError("Cycle in profile")
                seen.add(node)
                if frames[node] == target:
                    row["inclusive"] += 1
                    caller = frames.get(parents.get(node))
                    counts = row["callers"]
                    counts[caller] = counts.get(caller, 0) + 1
                    break
                node = parents.get(node)
    return rows
