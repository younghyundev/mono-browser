// Evaluate once before a transition. Read stopWatch() after it finishes.
// Store only timing and invoker types, never URLs or script contents.
(() => {
  const data = {hidden: document.hidden, gaps: [], tasks: [], resources: [], loaf: []};
  const start = performance.mark('mono-restart-start').startTime;
  let last, active = true;
  function frame() {
    if (!active) return;
    const t = performance.now() - start;
    data.first ??= t;
    data.hidden ||= document.hidden;
    if (last !== undefined && t - last > 1000 / 60) data.gaps.push([last, t]);
    last = t;
    requestAnimationFrame(frame);
  }
  const watchers = [];
  const visibility = () => { data.hidden ||= document.hidden; };
  document.addEventListener('visibilitychange', visibility);
  for (const type of ['longtask', 'resource', 'long-animation-frame']) {
    if (!PerformanceObserver.supportedEntryTypes.includes(type)) continue;
    const record = entries => {
      for (const entry of entries) {
        const row = [entry.startTime - start, entry.duration];
        if (type === 'resource') data.resources.push(row);
        if (type === 'longtask') data.tasks.push(row);
        if (type === 'long-animation-frame') {
          data.loaf.push([...row, entry.blockingDuration, entry.scripts.map(s =>
            [s.startTime - start, s.duration, s.invokerType, s.forcedStyleAndLayoutDuration])]);
        }
      }
    };
    const observer = new PerformanceObserver(list => record(list.getEntries()));
    observer.observe({type});
    watchers.push(() => {
      record(observer.takeRecords());
      observer.disconnect();
    });
  }
  window.stopWatch = () => {
    active = false;
    visibility();
    document.removeEventListener('visibilitychange', visibility);
    watchers.forEach(stop => stop());
    data.last = last ?? null;
    performance.mark('mono-restart-end');
    return data;
  };
  requestAnimationFrame(frame);
})()
