"""Patch the isolated copy of the scheduler, keeping production code unchanged."""


def variant(source, *, early=False):
    edits = {
        "function schedule() {": """let nativePending = null;
    function schedule() {
      if (nativePending) return;""",
        "if (!delayed || wait < 1) return wake();": """if (!delayed && period === 1000 / 240 && wait >= 1 &&
          !document.hidden && typeof window.__monoNativeWake === 'function') {
        const resume = () => {
          if (nativePending !== resume) return;
          nativePending = null;
          raf.call(window, nativeStep);
        };
        if (window.__monoNativeWake(wait, resume)) {
          nativePending = resume;
          return;
        }
      }
      if (!delayed || wait < 1) return wake();""",
        "deadline = earliest;": """deadline = earliest;
      if (nativePending) {
        nativePending = null;
        wake();
        return;
      }""",
        "function step(t) {": """function nativeStep(t) {
      // Accept the first native tick. The next deadline keeps the phase.
      step(t, true);
    }

    function step(t, fromNative = false) {""",
        "if (pending.size && enabled && !delayed && now < deadline)":
            "if (!fromNative && pending.size && enabled && !delayed && now < deadline)",
        "if (timer !== null || turns > 0) {": """if (timer !== null || turns > 0 || nativePending) {
        nativePending = null;""",
    }
    for old, new in edits.items():
        if source.count(old) != 1:
            raise ValueError(f"Unexpected scheduler source near {old}")
        source = source.replace(old, new)
    if early:
        # Request an ordinary rAF a millisecond early and keep the JS guard.
        source = source.replace("period === 1000 / 240 && wait >= 1 &&",
                                "period === 1000 / 240 && wait >= 2 &&")
        source = source.replace("__monoNativeWake(wait, resume)", "__monoNativeWake(wait - 1, resume)")
        source = source.replace("step(t, true);", "step(t);")
        source = source.replace("// Accept the first native tick. The next deadline keeps the phase.",
                                "// Recheck the deadline after an early wake.")
    return source
