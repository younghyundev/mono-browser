#pragma once

// Per-document experiment. Keep Chromium's scheduling for background tabs,
// preserve callback timestamps and never issue catch-up bursts after a stall.
constexpr char kToggleKartPacing[] = R"PACE(((target, desired, expectedOrigin = location.origin, lowLatency = false) => {
  if (!/^https?:$/.test(location.protocol) || location.origin !== expectedOrigin) return;
  const key = Symbol.for('mono.kart.pacing');
  if (!window[key]) {
    const raf = window.requestAnimationFrame;
    const cancel = window.cancelAnimationFrame;
    const pending = new Map();
    const batch = [];
    let count = 0;
    function remember(_, id) {
      batch[count++] = id;
    }
    let period = 0, inputSpacing = 1.5;
    let last = -Infinity, enabled = false, queued = false, deadline = 0, serial = 0xffffffff;

    let skipped = false, stalls = 0, delayed = false, timer = null;

    let channel = null, turns = 0;

    function wake() {
      turns = 0;
      timer = null;
      raf.call(window, step);
    }

    // Yield to the event loop between deadline checks. Only one private
    // message is in flight. A coarse or frozen clock cannot loop forever.
    function refine() {
      timer = null;
      if (!enabled || document.hidden || !pending.size ||
          performance.now() + .1 >= deadline || ++turns >= 256) {
        wake();
        return;
      }
      channel.port2.postMessage(0);
    }

    function schedule() {
      const wait = deadline - performance.now();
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
        timer = setTimeout(refine, Math.max(1, wait - 1.2));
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
      if (pending.size && enabled && !delayed && now < deadline) {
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
      last = now;
      deadline = Math.max(deadline + period, now + period * .75);
      queued = false;
      // Callbacks added during this batch belong to the next frame.
      count = 0;
      pending.forEach(remember);
      for (let i = 0; i < count; ++i) {
        const id = batch[i];
        const fn = pending.get(id);
        if (!fn) continue;
        pending.delete(id);
        try { fn.call(window, t); } catch (error) { reportError(error); }
      }
      if (!enabled && !pending.size && window.cancelAnimationFrame === remove)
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
      pending.set(id, fn);
      return id;
    }

    function remove(id) {
      if (!pending.delete(id >>> 0)) cancel.call(window, id);
    }

    window[key] = (hz, desired, fast = false) => {
      const spacing = hz === 240 && fast ? .75 : hz === 288 ? 1 : 1.5;
      const wasEnabled = enabled;
      enabled = desired ?? (!enabled || period !== 1000 / hz || inputSpacing !== spacing);
      if (enabled === wasEnabled && (!enabled || period === 1000 / hz)) {
        inputSpacing = spacing;
        return enabled;
      }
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
      window.cancelAnimationFrame = enabled || pending.size ? remove : cancel;
      return enabled;
    };
    window.addEventListener('pagehide', () => {
      if (enabled) window[key](240, false);
    }, true);
  }
  const active = window[key](target, desired, lowLatency);
  const notice = document.createElement('div');
  notice.textContent = active ? 'Mono · Pace ' + target + (target === 240 && lowLatency ? ' LL' : '') : 'Mono · Uncapped';
  notice.style.cssText = 'position:fixed;top:12px;left:12px;padding:8px 12px;' +
    'z-index:2147483647;background:#152026;color:white;pointer-events:none;font:14px system-ui';
  (document.fullscreenElement || document.documentElement).appendChild(notice);
  setTimeout(() => notice.remove(), 1500);
}))PACE";
