// Compile standalone with c++ -std=c++17 bench/test_density.cc -o /tmp/test_density
#include "../src/adaptive_density.h"
#include <cassert>

int main() {
  using D = AdaptiveDensity;
  D policy;
  assert(policy.ratio() == 1.0);
  auto hold = [&](int count, D::Sample sample) {
    for (int i = 0; i < count; ++i) assert(!policy.Observe(sample));
  };
  hold(2, D::Busy);
  hold(1, D::Interrupted);
  hold(1, D::Busy);
  hold(1, D::Mixed);
  hold(1, D::Busy);
  assert(policy.Observe(D::Busy) && policy.ratio() == 0.85);
  hold(2, D::Busy);
  assert(policy.Observe(D::Busy) && policy.ratio() == 0.675);
  hold(20, D::Busy);
  hold(9, D::Steady);
  hold(1, D::Mixed);
  hold(9, D::Steady);
  assert(policy.Observe(D::Steady) && policy.ratio() == 0.85);
  hold(10, D::Steady);
  assert(policy.Observe(D::Steady) && policy.ratio() == 1.0);
  hold(20, D::Steady);

  // Repeated failed upgrades extend the stable run required for that
  // boundary only. The first sample after each change is ignored.
  auto drop = [&]() {
    hold(2, D::Busy);
    assert(policy.Observe(D::Busy));
  };
  auto recover = [&](int stable) {
    hold(stable, D::Steady);
    assert(policy.Observe(D::Steady));
  };
  policy = {};
  drop();
  recover(10);
  drop();
  recover(20);
  drop();
  recover(30);
  drop();
  assert(policy.level() == 1);
  drop();
  assert(policy.level() == 2);
  recover(10);
  recover(30);
  assert(policy.level() == 0);

  // A lasting recovery clears the previous penalty.
  hold(10, D::Steady);
  hold(1, D::Busy);
  assert(policy.Observe(D::Busy));
  recover(10);
  hold(1, D::Busy);
  hold(1, D::Interrupted);
  hold(1, D::Busy);
  assert(policy.Observe(D::Busy));
  recover(10);
  assert(policy.level() == 0);

  // Interruptions also cancel a trial during the post-resize sample.
  hold(1, D::Interrupted);
  hold(1, D::Busy);
  assert(policy.Observe(D::Busy));
  recover(10);

  // An interruption while waiting clears retry history and stable samples.
  drop();
  hold(11, D::Steady);
  hold(1, D::Interrupted);
  hold(9, D::Steady);
  assert(policy.Observe(D::Steady) && policy.level() == 0);

  policy = D(true);
  assert(policy.ratio() == 1.25);
  drop();
  assert(policy.ratio() == 1);
  drop();
  assert(policy.ratio() == 0.85);
  hold(12, D::Busy);
  hold(9, D::Steady);
  hold(1, D::Interrupted);
  hold(9, D::Steady);
  assert(policy.Observe(D::Steady) && policy.ratio() == 1);
  recover(10);
  assert(policy.ratio() == 1.25);
  recover(10);
  assert(policy.ratio() == 1.5);
  drop();
  assert(policy.ratio() == 1.25);
  recover(20);
  hold(20, D::Steady);
  assert(policy.ratio() == 1.5);
}
