#pragma once

// One sample spans at least half a second. A single long callback must not
// reduce detail. Ignore the first sample after resizing the canvas.
class AdaptiveDensity {
 public:
  enum Sample { Interrupted = 0, Busy = 1, Steady = 2, Mixed = 3 };

  AdaptiveDensity() = default;
  explicit AdaptiveDensity(bool quality) : quality_(quality), level_(quality ? 1 : 0) {}

  int level() const { return level_; }
  double ratio() const {
    constexpr double quality[] = {1.5, 1.25, 1.0, 0.85};
    constexpr double standard[] = {1.0, 0.85, 0.675};
    return quality_ ? quality[level_] : standard[level_];
  }
  bool Observe(int sample) {
    if (sample == Interrupted) {
      trial_ = 0;
      for (auto& threshold : required_) threshold = 10;
    }
    if (settling_) {
      settling_ = false;
      return false;
    }
    busy_ = sample == Busy ? busy_ + 1 : 0;
    steady_ = sample == Steady ? steady_ + 1 : 0;

    if (busy_ >= 2 && level_ < (quality_ ? 3 : 2)) {
      // A failed upgrade delays only the next attempt at this scale.
      if (trial_ && required_[level_] < 30) required_[level_] += 10;
      trial_ = 0;
      ++level_;
    } else if (level_ > 0 && steady_ >= required_[level_ - 1]) {
      --level_;
      trial_ = 6;
    } else {
      if (trial_ && --trial_ == 0) required_[level_] = 10;
      return false;
    }
    settling_ = true;
    busy_ = steady_ = 0;
    return true;
  }

 private:
  bool quality_ = false;
  int level_ = 0;
  unsigned busy_ = 0;
  unsigned steady_ = 0;
  // Indexed by the higher-quality destination.
  unsigned required_[3] = {10, 10, 10};
  unsigned trial_ = 0;
  bool settling_ = true;
};

// No page state or input is retained. The observer requests one window at
// a time and discards any result that arrives after navigation or opt-out.
constexpr char kSampleFrames[] = R"RAF((quality => new Promise(resolve => {
  // Without a pacing target use a 60 Hz budget. Never infer GPU load
  // from a single delayed callback or an interrupted sample.
  function targetRate() {
    if (!quality) return 0;
    const pacing = window[Symbol.for('mono.kart.pacing')];
    const rate = typeof pacing?.rate === 'function' ? pacing.rate() : 0;
    return Number.isFinite(rate) && rate >= 60 && rate <= 288 ? rate : 0;
  }
  const target = targetRate();
  const budget = 1000 / (target || 60);
  let start, last, longest = 0, slow = 0, count = 0, interrupted = false;
  function tick(t) {
    if (last === undefined) start = t;
    else {
      const delta = t - last;
      if (delta > longest) longest = delta;
      if (document.hidden || delta > 1000) interrupted = true;
      if (delta > (quality ? budget * 1.5 : 20)) ++slow;
      ++count;
      if (t - start >= 500 && (!quality || interrupted || count >= 2)) {
        if (interrupted || target !== targetRate() || !document.querySelector('canvas')) return resolve(0);
        if (quality) {
          const mean = (t - start) / count;
          if ((slow >= 3 && slow * 10 >= count) ||
              (count === 2 && slow === 2) ||
              (count >= 3 && (t - start - longest) / (count - 1) > budget * 1.25))
            return resolve(1);
          return resolve(slow <= 1 && mean <= budget * 1.04 ? 2 : 3);
        }
        if (slow >= 3 && slow * 10 >= count) return resolve(1);
        return resolve(slow <= 1 && t - start < 18 * count ? 2 : 3);
      }
    }
    last = t;
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
})))RAF";
