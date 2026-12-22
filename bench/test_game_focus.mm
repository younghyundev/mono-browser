// Test without installing a system event tap or posting keyboard input.
#include "../src/game_focus_mac.h"
#include <cassert>
#include <initializer_list>

int main() {
  using game_focus::Filter;
  constexpr CGEventFlags arrow = kCGEventFlagMaskNumericPad | kCGEventFlagMaskSecondaryFn;
  constexpr CGEventFlags ctrl = kCGEventFlagMaskControl;
  for (auto key : {kVK_LeftArrow, kVK_RightArrow, kVK_UpArrow}) {
    assert(Filter(key, arrow) == arrow);
    assert(Filter(key, arrow | ctrl | NX_DEVICELCTLKEYMASK) == arrow);
    assert(Filter(key, arrow | ctrl | NX_DEVICERCTLKEYMASK) == arrow);
    for (auto extra : {kCGEventFlagMaskAlternate, kCGEventFlagMaskShift, kCGEventFlagMaskCommand}) {
      auto flags = arrow | ctrl | extra;
      assert(Filter(key, flags) == flags);
    }
  }
  assert(Filter(kVK_DownArrow, ctrl) == ctrl);
  assert(Filter(kVK_ANSI_Q, kCGEventFlagMaskCommand) == kCGEventFlagMaskCommand);
  assert(Filter(kVK_Tab, kCGEventFlagMaskCommand) == kCGEventFlagMaskCommand);
  assert(Filter(kVK_ANSI_A, ctrl) == ctrl);
  game_focus::requested = true;
  game_focus::Handle(nullptr, kCGEventTapDisabledByTimeout, nullptr, nullptr);
  assert(!game_focus::requested);
}
