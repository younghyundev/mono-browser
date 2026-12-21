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
}
