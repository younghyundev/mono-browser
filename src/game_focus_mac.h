#pragma once
#import <Cocoa/Cocoa.h>
#include <Carbon/Carbon.h>
#include <IOKit/hidsystem/IOLLEvent.h>

namespace game_focus {
// Main run loop only. Never consume arrow events or change global settings.
inline CGEventFlags Filter(CGKeyCode key, CGEventFlags flags) {
  constexpr auto modifiers = kCGEventFlagMaskControl | kCGEventFlagMaskCommand |
                             kCGEventFlagMaskAlternate | kCGEventFlagMaskShift;
  if ((flags & modifiers) != kCGEventFlagMaskControl ||
      (key != kVK_UpArrow && key != kVK_LeftArrow && key != kVK_RightArrow))
    return flags;
  return flags & ~(kCGEventFlagMaskControl | NX_DEVICELCTLKEYMASK | NX_DEVICERCTLKEYMASK);
}

inline CFMachPortRef tap = nullptr;
inline bool requested = false;

inline void Stop() {
  if (!tap) return;
  CFMachPortInvalidate(tap);
  CFRelease(tap);
  tap = nullptr;
}

inline CGEventRef Handle(CGEventTapProxy, CGEventType type, CGEventRef event, void*) {
  if (type == kCGEventTapDisabledByTimeout || type == kCGEventTapDisabledByUserInput) {
    requested = false;
    Stop();
    return event;
  }
  if (!requested || !NSApp.active || !event) return event;
  auto flags = CGEventGetFlags(event);
  auto key = static_cast<CGKeyCode>(CGEventGetIntegerValueField(event, kCGKeyboardEventKeycode));
  auto filtered = Filter(key, flags);
  if (flags != filtered) CGEventSetFlags(event, filtered);
  return event;
}

inline bool Start() {
  if (tap) return true;
  tap = CGEventTapCreate(kCGSessionEventTap, kCGHeadInsertEventTap,
                         kCGEventTapOptionDefault,
                         CGEventMaskBit(kCGEventKeyDown) | CGEventMaskBit(kCGEventKeyUp),
                         Handle, nullptr);
  if (!tap) return false;
  auto source = CFMachPortCreateRunLoopSource(nullptr, tap, 0);
  if (!source) {
    Stop();
    return false;
  }
  CFRunLoopAddSource(CFRunLoopGetMain(), source, kCFRunLoopCommonModes);
  CFRelease(source);
  CGEventTapEnable(tap, true);
  if (CGEventTapIsEnabled(tap)) return true;
  Stop();
  return false;
}
}  // namespace game_focus
