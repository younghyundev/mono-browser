#pragma once

#include <string>

namespace mono {
enum Control {
  Library = 101, Back, Reload, Address, Open, Save, Meter, Benchmark, Audio,
  Focus, Mode, Compact, Density, AutoDensity, Toolbar,
  ChooseSync, ChooseUncapped, ChooseUncapped1x, ChooseSync1x,
  Pace120, Pace240, Pace288, LargeHeap, HeroVelocity, HeroApex, HeroOrbit, MediumDensity,
  CollectMemory, SaveProfile, DeleteProfile, CyclePace
};

struct MenuState {
  bool enabled = true;
  bool checked = false;
  std::string title;
};

// AppKit and CEF Views share the main thread on macOS.
MenuState Status(int command);
void Perform(int command);
}  // namespace mono
