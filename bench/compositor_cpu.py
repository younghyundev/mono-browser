"""Sample selected Chromium threads on macOS using libproc."""
import ctypes as ct
import struct
import time

# sys/proc_info.h: proc_threadinfo, including the 64-byte pth_name.
INFO = struct.Struct("=QQ32x64s")
NAMES = {"gpu-process": ("CrGpuMain", "VizCompositorThread"),
         "renderer": ("CrRendererMain", "Compositor")}


def thread_times(pids):
    """Yield PID, thread ID, name and cumulative CPU nanoseconds on macOS."""
    info = ct.CDLL("/usr/lib/libproc.dylib", use_errno=True).proc_pidinfo
    info.argtypes = [ct.c_int, ct.c_int, ct.c_uint64, ct.c_void_p, ct.c_int]
    ids = (ct.c_uint64 * 1024)()
    buf = ct.create_string_buffer(INFO.size)
    for pid in pids:
        size = info(pid, 6, 0, ids, ct.sizeof(ids))  # PROC_PIDLISTTHREADS
        if not 0 < size < ct.sizeof(ids) or size % 8:
            raise RuntimeError("Incomplete thread list")
        for tid in ids[:size // 8]:
            if info(pid, 5, tid, buf, INFO.size) != INFO.size:  # PROC_PIDTHREADINFO
                continue  # Short-lived workers may exit during enumeration.
            user, system, raw = INFO.unpack(buf.raw)
            name = raw.partition(b"\0")[0].decode(errors="replace")
            yield pid, tid, name, user + system


def snapshot(processes):
    """Pass a mapping from PID to Chromium --type. Retain only named threads."""
    start = time.monotonic()
    pids = [pid for pid, kind in processes.items() if kind in NAMES]
    values = {(pid, tid, name): ns * 1e-9 for pid, tid, name, ns in thread_times(pids)
              if name in NAMES[processes[pid]]}
    return start, values


def breakdown(first, last):
    start, before = first
    end, after = last
    required = {name for names in NAMES.values() for name in names}
    if before.keys() != after.keys() or {key[2] for key in before} != required or end <= start:
        raise ValueError("Missing or changed compositor threads or invalid interval")
    totals = dict.fromkeys(required, 0.0)
    for key, value in before.items():
        elapsed = after[key] - value
        if not 0 <= elapsed <= (end - start) * 1.01:
            raise ValueError("Invalid thread CPU delta")
        totals[key[2]] += 100 * elapsed / (end - start)
    return totals
