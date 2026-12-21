#pragma once

// One sample spans at least half a second. A single long callback must not
// reduce detail. Ignore the first sample after resizing the canvas.
class AdaptiveDensity {
 public:
  enum Sample { Interrupted = 0, Busy = 1, Steady = 2, Mixed = 3 };

  int level() const { return level_; }
  double ratio() const { return level_ == 0 ? 1.0 : level_ == 1 ? 0.85 : 0.675; }
  bool Observe(int sample) {
    if (settling_) {
      settling_ = false;
      return false;
    }
    busy_ = sample == Busy ? busy_ + 1 : 0;
    steady_ = sample == Steady ? steady_ + 1 : 0;
    if (busy_ >= 2 && level_ < 2) {
      ++level_;
    } else if (steady_ >= 10 && level_ > 0) {
      --level_;
    } else {
      return false;
    }
    settling_ = true;
    busy_ = steady_ = 0;
    return true;
  }

 private:
  int level_ = 0;
  unsigned busy_ = 0;
  unsigned steady_ = 0;
  bool settling_ = true;
};

// No page state or input is retained. The observer requests one window at
// a time and discards any result that arrives after navigation or opt-out.
constexpr char kSampleFrames[] = R"RAF(new Promise(resolve => {
  let start, last, slow = 0, count = 0, interrupted = false;
  function tick(t) {
    if (last === undefined) start = t;
    else {
      const delta = t - last;
      if (document.hidden || delta > 1000) interrupted = true;
      if (delta > 20) ++slow;
      ++count;
      if (t - start >= 500) {
        if (interrupted || !document.querySelector('canvas')) return resolve(0);
        if (slow >= 3 && slow * 10 >= count) return resolve(1);
        return resolve(slow <= 1 && t - start < 18 * count ? 2 : 3);
      }
    }
    last = t;
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
}))RAF";
