#pragma once

// Per-document experiment. Keep Chromium's scheduling for background tabs,
// preserve callback timestamps and never issue catch-up bursts after a stall.
constexpr char kToggleKartPacing[] = R"PACE(((target, desired, expectedOrigin = location.origin, lowLatency = false, adaptive = false, display = false) => {
  if (!/^https?:$/.test(location.protocol) || location.origin !== expectedOrigin) return;
  const key = Symbol.for('mono.kart.pacing');
  if (!window[key]) {
    const raf = window.requestAnimationFrame;
    const cancel = window.cancelAnimationFrame;
    // Reuse a few ordered slots instead of inserting and deleting the same
    // small set of callbacks in a Map every frame. Bursts still use a Map.
    const ids = new Uint32Array(8), callbacks = [];
    for (let i = 0; i < ids.length; ++i) callbacks.push(undefined);
    let used = 0;
    const overflow = new Map();
    function add(fn, id) {
      ids[used] = id;
      callbacks[used++] = fn;
    }
    function take(id) {
      for (let i = 0; i < used; ++i) {
        if (ids[i] !== id) continue;
        const fn = callbacks[i];
        for (++i; i < used; ++i) {
          ids[i - 1] = ids[i];
          callbacks[i - 1] = callbacks[i];
        }
        callbacks[--used] = undefined;
        return fn;
      }
      if (!overflow.size) return;
      const fn = overflow.get(id);
      if (fn) overflow.delete(id);
      return fn;
    }
    let batch = [];
    let count = 0;
    function remember(_, id) {
      batch[count++] = id;
    }
    const fastSpacing = .4;
    let period = 0, inputSpacing = 1.5;
    let last = -Infinity, enabled = false, queued = false, deadline = 0, serial = 0xffffffff;

    let skipped = false, stalls = 0, delayed = false, timer = null;

    let channel = null, turns = 0;

    // Use completed callback work and delivered intervals, not GPU utilization.
    const rates = [120, 180, 240, 288];
    let matchDisplay = false, auto = false, level = 2, work = 0;
    let since = 0, samples = 0, late = 0, spare = 0, good = 0, retry = 0;
    function resetWindow(now) {
      since = now;
      samples = late = spare = 0;
    }

    function adjust(now) {
      const gap = now - last;
      if (document.hidden || gap > 250 || (!used && !overflow.size)) {
        resetWindow(now);
        good = 0;
        return;
      }
      samples++;
      if (gap > period * 1.35 || work > period * .9) late++;
      if (level < rates.length - 1 && gap <= period * 1.15 &&
          work < .7 * 1000 / rates[level + 1]) spare++;
      if (now - since < 1000) return;

      const previous = level;
      if (late >= samples * .15) {
        good = 0;
        if (level > 0) level--;
        retry = now + 8000;
      } else {
        good = spare >= samples * .9 && late <= samples * .03 ? good + 1 : 0;
        if (good >= 3 && now >= retry && level < rates.length - 1) {
          level++;
          good = 0;
        }
      }
      resetWindow(now);
      if (level !== previous) {
        period = 1000 / rates[level];
        deadline = now;
      }
    }

    function wake() {
      turns = 0;
      timer = null;
      raf.call(window, step);
    }

    // Yield to the event loop between deadline checks. Only one private
    // message is in flight. A coarse or frozen clock cannot loop forever.
    function refine() {
      timer = null;
      if (!enabled || document.hidden || (!used && !overflow.size) ||
          performance.now() + .1 >= deadline || ++turns >= 256) {
        wake();
        return;
      }
      channel.port2.postMessage(0);
    }

    function schedule() {
      const wait = deadline - performance.now();
      // Sleep through most of the interval, then let native ticks finish it.
      if (matchDisplay && !delayed && wait >= 2 && !document.hidden) {
        timer = setTimeout(wake, Math.floor(wait - 1));
        return;
      }
      if (!delayed || wait < 1) return wake();
      // After repeated stalls, start the 240 Hz timer slightly early.
      // Let input advance the deadline during the final fraction of a frame.
      if (period === 1000 / 240 && wait >= 2 && !document.hidden &&
          typeof MessageChannel === 'function') {
        if (!channel) {
          channel = new MessageChannel();
          const current = channel;
          current.port1.onmessage = () => {
            if (channel === current) refine();
          };
        }
        turns = 0;
        // A shorter final polling window avoids excess messages in fixed 240 LL.
        const lead = inputSpacing === fastSpacing ? .8 : 1.2;
        timer = setTimeout(refine, Math.max(1, wait - lead));
        return;
      }
      const cap = period === 1000 / 240 && wait < period + 1;
      timer = setTimeout(wake, cap ? Math.min(wait, period) : wait);
    }

    // Prioritize discrete button changes, never continuous pointer motion.
    // Several events in one batch share the same earliest deadline.
    function prioritize(event) {
      if (!event.isTrusted || event.repeat || event.isComposing ||
          event.target?.isContentEditable ||
          event.target?.matches?.('input, textarea, select')) return;
      const earliest = last + inputSpacing;
      if (deadline <= earliest) return;
      deadline = earliest;
      if (timer !== null) {
        clearTimeout(timer);
        schedule();
      }
    }

    function step(t) {
      const now = performance.now();
      // At high adaptive rates, use a nearby native tick instead of skipping
      // it. Keep the original deadline as the phase anchor and the 75% floor.
      if ((used || overflow.size) && enabled && !delayed && now < deadline &&
          !(auto && level >= 2 && deadline - now <= .5 && now - last >= .75 * period)) {
        skipped = true;
        raf.call(window, step);
        return;
      }
      // On some scenes a tick without drawing is followed by a long wait.
      // After two consecutive cycles, defer the request and use its first tick.
      if (!delayed) {
        // A repeated ~19 ms wait also misses two intervals at 120 Hz.
        const threshold = Math.min(3 * period, 12.5);
        stalls = skipped && !document.hidden && now - last > threshold ? stalls + 1 : 0;
        delayed = stalls >= 2;
        skipped = false;
      }
      if (enabled && auto) adjust(now);
      last = now;
      deadline = Math.max(deadline + period, now + period * .75);
      queued = false;
      // Callbacks added during this batch belong to the next frame.
      count = 0;
      for (let i = 0; i < used; ++i) batch[count++] = ids[i];
      if (overflow.size) overflow.forEach(remember);
      for (let i = 0; i < count; ++i) {
        const id = batch[i];
        const fn = take(id);
        if (!fn) continue;
        try { fn.call(window, t); } catch (error) { reportError(error); }
      }
      // Keep scratch storage for steady workloads, but release a burst of
      // IDs once the queue drains or shrinks substantially.
      if (overflow.size && used + overflow.size <= ids.length) {
        overflow.forEach(add);
        overflow.clear();
      }
      if (batch.length > 1024 && (used + overflow.size) * 4 < batch.length) batch = [];
      if (enabled && auto) work = performance.now() - now;
      if (!enabled && !used && !overflow.size && window.cancelAnimationFrame === remove)
        window.cancelAnimationFrame = cancel;
    }

    function request(fn) {
      if (!enabled) return raf.call(window, fn);
      if (typeof fn !== 'function') throw new TypeError('Expected a frame callback');
      if (!queued) {
        schedule();
        queued = true;
      }
      // Use the upper half of the unsigned ID space for synthetic handles.
      if (serial < 0x80000000) serial = 0xffffffff;
      const id = serial--;
      // Do not overtake older callbacks after a cancellation frees a slot.
      if (used < ids.length && !overflow.size) add(fn, id);
      else overflow.set(id, fn);
      return id;
    }

    function remove(id) {
      if (!take(id >>> 0)) cancel.call(window, id);
    }

    window[key] = (hz, desired, fast = false, adapt = false, match = false) => {
      const nextAuto = hz === 240 && adapt;
      const spacing = match || nextAuto ? .75 :
        hz === 240 && fast ? fastSpacing : hz === 288 ? 1 : 1.5;
      const wasEnabled = enabled;
      const sameMode = matchDisplay === match && auto === nextAuto && (auto || period === 1000 / hz);
      enabled = desired ?? (!enabled || !sameMode || inputSpacing !== spacing);
      if (enabled === wasEnabled && (!enabled || sameMode)) {
        inputSpacing = spacing;
        return enabled;
      }
      matchDisplay = enabled && match;
      auto = enabled && nextAuto;
      level = 2;
      work = good = retry = 0;
      resetWindow(0);
      period = 1000 / hz;
      inputSpacing = spacing;
      deadline = 0;
      last = -Infinity;
      skipped = delayed = false;
      stalls = 0;
      if (channel) {
        channel.port1.close();
        channel.port2.close();
        channel = null;
      }
      if (timer !== null || turns > 0) {
        if (timer !== null) clearTimeout(timer);
        wake();
      }
      for (const type of ['keydown', 'keyup', 'mousedown', 'mouseup']) {
        if (!wasEnabled) window.addEventListener(type, prioritize, true);
        else if (!enabled) window.removeEventListener(type, prioritize, true);
      }
      window.requestAnimationFrame = enabled ? request : raf;
      window.cancelAnimationFrame = enabled || used || overflow.size ? remove : cancel;
      return enabled;
    };
    window[key].rate = () => enabled ? Math.round(1000 / period) : 0;
    window.addEventListener('pagehide', () => {
      if (enabled) window[key](240, false);
    }, true);
  }
  const active = window[key](target, desired, lowLatency, adaptive, display);
  const notice = document.createElement('div');
  const label = display ? 'Display ' + target : adaptive && target === 240 ? 'Adaptive' :
    target + (target === 240 && lowLatency ? ' LL' : '');
  notice.textContent = active ? 'Mono · Pace ' + label : 'Mono · Uncapped';
  notice.style.cssText = 'position:fixed;top:12px;left:12px;padding:8px 12px;' +
    'z-index:2147483647;background:#152026;color:white;pointer-events:none;font:14px system-ui';
  (document.fullscreenElement || document.documentElement).appendChild(notice);
  setTimeout(() => notice.remove(), 1500);
}))PACE";
