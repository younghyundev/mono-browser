// Based on cefsimple. Copyright (c) 2013 The Chromium Embedded Framework Authors.
// See CEF-LICENSE.txt.
#include "tests/cefsimple/simple_app.h"
#include "tests/cefsimple/simple_handler.h"
#include "tests/cefsimple/mono_commands.h"
#if defined(OS_WIN)
#include "tests/cefsimple/update_config.h"
#include <winsparkle.h>
#endif
#include "include/cef_parser.h"
#include "include/base/cef_callback.h"
#include "include/wrapper/cef_closure_task.h"
#if defined(OS_MAC)
int MonoDisplayHz(void* handle);
void MonoCancelCleanup();
#endif
#include "include/cef_command_line.h"
#include "tests/cefsimple/orbit.h"
#include "tests/cefsimple/heroes.h"
#include "tests/cefsimple/adaptive_density.h"
#include "tests/cefsimple/kart_pacing.h"
#include "include/cef_devtools_message_observer.h"
#include <cstdlib>
#include <cstdio>
#include "include/cef_path_util.h"
#include "include/views/cef_browser_view.h"
#include "include/views/cef_box_layout.h"
#include "include/views/cef_label_button.h"
#include "include/views/cef_textfield.h"
#include "include/views/cef_window.h"
#include <chrono>
#include <filesystem>
#include <fstream>
#include <set>
#include <map>
#include <sstream>

namespace {
using namespace mono;
class Shell;
Shell* current_shell = nullptr;  // UI thread only, cleared before the window is released.
constexpr auto kPaper = 0xfff7f6f2;
#if !defined(OS_MAC)
constexpr auto kInk = 0xff242620;
#endif

std::string WebURL(std::string text) {
  if (text.empty() || text.find_first_of("\r\n\t") != std::string::npos)
    return {};
  if (text.find("://") == std::string::npos)
    text = "https://" + text;
  CefURLParts parts;
  if (!CefParseURL(text, parts) || !parts.host.length || parts.username.length ||
      parts.password.length) return {};
  auto scheme = CefString(&parts.scheme).ToString();
  if (scheme != "https" && scheme != "http") return {};
  return CefString(&parts.spec).ToString();
}

std::filesystem::path DataDirectory() {
#if defined(OS_WIN)
  if (const auto* test = _wgetenv(L"MONO_TEST_PROFILE")) {
#else
  if (const auto* test = std::getenv("MONO_TEST_PROFILE")) {
#endif
    const std::filesystem::path profile(test);
    if (!profile.is_absolute()) return {};
    std::error_code ec;
    std::filesystem::create_directories(profile, ec);
    return ec ? std::filesystem::path{} : profile;
  }
  // Resolve before CEF's path service is initialized at process startup.
#if defined(OS_MAC)
  const char* home = std::getenv("HOME");
  if (!home || !std::filesystem::path(home).is_absolute()) return {};
  auto folder = std::filesystem::path(home) / "Library/Application Support/Mono Browser";
#elif defined(OS_WIN)
  wchar_t path[32768];
  const DWORD length = GetEnvironmentVariableW(L"APPDATA", path, 32768);
  if (!length || length >= 32768) return {};
  auto folder = std::filesystem::path(path) / "Mono Browser";
  if (!folder.is_absolute()) return {};
#else
  CefString base;
  if (!CefGetPath(PK_USER_DATA, base)) return {};
  auto folder = std::filesystem::path(base.ToString16()) / "Mono Browser";
#endif
  std::error_code ec;
  std::filesystem::create_directories(folder, ec);
  if (ec) return {};
  return folder;
}

std::filesystem::path SavePath() {
  auto folder = DataDirectory();
  if (folder.empty()) return {};
  const auto file = folder / "favorites.txt";
  if (std::getenv("MONO_TEST_PROFILE")) return file;
  std::error_code ec;
  const auto legacy = folder.parent_path() / "GameBrowser" / "favorites.txt";
  if (!std::filesystem::exists(file, ec) && std::filesystem::exists(legacy, ec)) {
    std::filesystem::copy_file(legacy, file, std::filesystem::copy_options::skip_existing, ec);
    if (ec) return legacy;
  }
  return file;
}

std::filesystem::path ModePath() {
  auto folder = DataDirectory();
  return folder.empty() ? folder : folder / "render-mode.txt";
}

#if defined(OS_MAC)
constexpr char kLargeHeapFlag[] = "--max-semi-space-size=64";

std::filesystem::path HeapPath() {
  auto folder = DataDirectory();
  return folder.empty() ? folder : folder / "v8-semi-space.txt";
}

std::filesystem::path CleanupPath() {
  auto folder = DataDirectory();
  return folder.empty() ? folder : folder / "background-cleanup.txt";
}

bool BackgroundCleanupSelected() {
  std::ifstream file(CleanupPath());
  std::string value;
  return std::getline(file, value) && value == "on";
}

bool LargeHeapSelected() {
  std::ifstream file(HeapPath());
  std::string value;
  return std::getline(file, value) && value == "64";
}
#endif

enum class RenderMode { Sync, Uncapped, Uncapped1x, Sync1x, Pipeline1x };

constexpr char kPipelineSwitch[] = "run-all-compositor-stages-before-draw";

bool IsUncapped(RenderMode mode) {
  return mode == RenderMode::Uncapped || mode == RenderMode::Uncapped1x ||
         mode == RenderMode::Pipeline1x;
}

RenderMode SavedMode() {
  std::ifstream file(ModePath());
  std::string name;
  std::getline(file, name);
#if defined(OS_MAC)
  if (name == "pipeline-1x") return RenderMode::Pipeline1x;
  if (name == "sync-1x") return RenderMode::Sync1x;
  if (name == "uncapped-1x") return RenderMode::Uncapped1x;
#endif
  return name == "uncapped" ? RenderMode::Uncapped : RenderMode::Sync;
}

RenderMode ActiveMode() {
  auto flags = CefCommandLine::GetGlobalCommandLine();
  const bool uncapped = flags->HasSwitch("disable-frame-rate-limit");
#if defined(OS_MAC)
  if (flags->GetSwitchValue("force-device-scale-factor") == "1") {
    if (uncapped && flags->HasSwitch(kPipelineSwitch)) return RenderMode::Pipeline1x;
    return uncapped ? RenderMode::Uncapped1x : RenderMode::Sync1x;
  }
#endif
  return uncapped ? RenderMode::Uncapped : RenderMode::Sync;
}

RenderMode NextMode(RenderMode current) {
  if (current == RenderMode::Sync) return RenderMode::Uncapped;
#if defined(OS_MAC)
  if (current == RenderMode::Uncapped) return RenderMode::Uncapped1x;
  if (current == RenderMode::Uncapped1x) return RenderMode::Pipeline1x;
  if (current == RenderMode::Pipeline1x) return RenderMode::Sync1x;
#endif
  return RenderMode::Sync;
}

const char* ModeLabel(RenderMode mode) {
  if (mode == RenderMode::Pipeline1x)
    return MenuText("프레임 제한 해제 1배 + 전체 합성 (실험)", "Uncapped 1x + Full Pipeline (Experimental)");
  if (mode == RenderMode::Uncapped1x) return MenuText("프레임 제한 해제 1배", "Uncapped 1x");
  if (mode == RenderMode::Sync1x) return MenuText("수직 동기화 1배", "Sync 1x");
  return mode == RenderMode::Uncapped ? MenuText("프레임 제한 해제", "Uncapped") : MenuText("수직 동기화", "Sync");
}

std::set<std::string> Favorites() {
  std::ifstream file(SavePath());
  std::set<std::string> result;
  std::string line;
  while (std::getline(file, line))
    if (!line.empty() && WebURL(line) == line) result.insert(line);
  return result;
}

constexpr char kHomePrefix[] = "data:text/html;charset=utf-8;mono=home;base64,";

std::filesystem::path HeroPath() {
  auto folder = DataDirectory();
  return folder.empty() ? folder : folder / "hero.txt";
}

int SavedHero() {
  std::ifstream file(HeroPath());
  std::string name;
  std::getline(file, name);
  if (name == "apex") return HeroApex;
  if (name == "orbit") return HeroOrbit;
  return HeroVelocity;
}

std::string Home() {
  const int hero = SavedHero();
  auto chunks = hero == HeroApex ? kHeroApex : hero == HeroOrbit ? kHeroOrbit : kHeroVelocity;
  std::string html = R"HTML(<!doctype html><html lang="ko"><meta charset=utf-8>
  <meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';img-src data:">
  <title>Mono Browser</title><style>
  body{margin:0;background:#000;font:500 14px system-ui;color-scheme:dark}
  img{position:fixed;inset:0;width:100%;height:100%;object-fit:cover}
  @media(max-aspect-ratio:1/2),(min-aspect-ratio:3/1){img{object-fit:contain}}
  nav{position:fixed;bottom:5vh;left:5vw;right:5vw;max-height:24vh;overflow:auto;
      display:flex;flex-wrap:wrap;justify-content:center;gap:10px;padding:6px}
  a{color:white;background:#101115e6;border:1px solid #ffffff40;border-radius:24px;
    text-decoration:none;max-width:min(28ch,75vw);padding:10px 18px;white-space:nowrap;
    overflow:hidden;text-overflow:ellipsis}
  a:hover,a:focus-visible{background:#fff;color:#111}
  </style><img alt="Mono Browser" src="data:image/jpeg;base64,)HTML";
  for (; *chunks; ++chunks) html += *chunks;
  html += R"HTML(">)HTML";
  const auto saved = Favorites();
  if (!saved.empty()) html += R"HTML(<nav aria-label="즐겨찾기">)HTML";
  for (const auto& url : saved) {
    std::string safe;
    for (char c : url) {
      if (c == '&') safe += "&amp;";
      else if (c == '"') safe += "&quot;";
      else if (c == '<') safe += "&lt;";
      else if (c == '>') safe += "&gt;";
      else safe += c;
    }
    html += "<a href=\"" + safe + "\" title=\"" + safe + "\">" + safe + "</a>";
  }
  if (!saved.empty()) html += "</nav>";
  return kHomePrefix +
         CefBase64Encode(html.data(), html.size()).ToString();
}

class DensityController : public CefDevToolsMessageObserver {
 public:
  // Persisted in site-profiles.txt. Keep these values stable.
  enum Mode { Native = 0, Fixed = 1, Medium = 2, Automatic = 3, One = 4, Balanced = 5, High = 6, Quality = 7 };
  Mode mode() const { return mode_; }
  static bool IsAdaptive(Mode mode) { return mode == Automatic || mode == Quality; }
  double ratio() const {
    if (mode_ == Fixed) return 0.675;
    if (mode_ == Medium) return 0.85;
    if (mode_ == One) return 1.0;
    if (mode_ == Balanced) return 1.25;
    if (mode_ == High) return 1.5;
    return policy_.ratio();
  }

  void Set(CefRefPtr<CefBrowser> browser, Mode mode, bool sample = true) {
    pending_ = 0;
    policy_ = AdaptiveDensity(mode == Quality);
    mode_ = mode;
    if (IsAdaptive(mode) && !registration_) {
      registration_ = browser->GetHost()->AddDevToolsMessageObserver(this);
      if (!registration_) mode_ = Native;
    }
    Apply(browser);
    if (sample && IsAdaptive(mode_)) Sample(browser);
  }

  void Pause() { pending_ = 0; }
  void Stop() {
    Pause();
    registration_ = nullptr;
  }

  void OnDevToolsMethodResult(CefRefPtr<CefBrowser> browser, int id,
                              bool success, const void* data, size_t size) override {
    if (!pending_ || id != pending_ || !IsAdaptive(mode_)) return;
    pending_ = 0;
    // Page scripts can replace timing APIs. Never let an immediate result
    // trigger an unbounded stream of evaluations.
    if (success && std::chrono::steady_clock::now() - started_ <
                       std::chrono::milliseconds(350)) {
      Set(browser, Native);
      return;
    }
    auto value = success ? CefParseJSON(data, size, JSON_PARSER_RFC) : nullptr;
    auto result = value && value->GetType() == VTYPE_DICTIONARY
                      ? value->GetDictionary()->GetDictionary("result") : nullptr;
    if (!result || result->GetType("value") != VTYPE_INT) {
      // A navigation can invalidate the execution context. OnLoadEnd restarts sampling.
      if (!browser->IsLoading()) Set(browser, Native);
      return;
    }
    if (policy_.Observe(result->GetInt("value"))) Apply(browser);
    if (IsAdaptive(mode_)) Sample(browser);
  }

 private:
  void Sample(CefRefPtr<CefBrowser> browser) {
    auto params = CefDictionaryValue::Create();
    params->SetString("expression", std::string(kSampleFrames) + (mode_ == Quality ? "(true)" : "(false)"));
    params->SetBool("awaitPromise", true);
    params->SetBool("returnByValue", true);
    params->SetBool("silent", true);
    started_ = std::chrono::steady_clock::now();
    pending_ = browser->GetHost()->ExecuteDevToolsMethod(0, "Runtime.evaluate", params);
    if (!pending_) Set(browser, Native);
  }

  void Apply(CefRefPtr<CefBrowser> browser) {
    auto params = CefDictionaryValue::Create();
    if (mode_ != Native) {
      // Zero dimensions leave layout and input coordinates tied to the native view.
      params->SetInt("width", 0);
      params->SetInt("height", 0);
      params->SetDouble("deviceScaleFactor", ratio());
      params->SetBool("mobile", false);
    }
    const char* method = mode_ == Native ? "Emulation.clearDeviceMetricsOverride"
                                         : "Emulation.setDeviceMetricsOverride";
    const bool sent = browser->GetHost()->ExecuteDevToolsMethod(0, method, params) != 0;
    if (!sent) {
      mode_ = Native;
    } else {
      // A DPR-only change need not fire resize. Some games allocate their
      // canvas backing buffers exclusively from a window resize handler.
      auto frame = browser->GetMainFrame();
      if (frame && frame->IsValid())
        frame->ExecuteJavaScript(
            "requestAnimationFrame(()=>window.dispatchEvent(new Event('resize')))",
            "", 1);
    }
    if (!IsAdaptive(mode_)) registration_ = nullptr;
    auto view = CefBrowserView::GetForBrowser(browser);
    auto window = view ? view->GetWindow() : nullptr;
    if (!window || !window->GetViewForID(Density)) return;
    auto fixed = window->GetViewForID(Density)->AsButton()->AsLabelButton();
    auto automatic = window->GetViewForID(AutoDensity)->AsButton()->AsLabelButton();
    fixed->SetText(!sent ? "Error" : mode_ == Fixed ? "0.675x" : "DPR");
    const char* labels[] = {"A 1x", "A .85", "A .675"};
    automatic->SetText(mode_ == Automatic ? labels[policy_.level()] : "Auto");
    automatic->SetBackgroundColor(mode_ == Automatic ? 0xffdce8cf : kPaper);
    window->Layout();
  }

  std::chrono::steady_clock::time_point started_;
  CefRefPtr<CefRegistration> registration_;
  AdaptiveDensity policy_;
  Mode mode_ = Native;
  int pending_ = 0;
  IMPLEMENT_REFCOUNTING(DensityController);
};

// Keep only the canonical HTTP(S) origin. Paths, credentials and queries
// must never become part of a saved site key or a script argument.
std::string SiteOrigin(const std::string& url) {
  if (!url.starts_with("http://") && !url.starts_with("https://")) return {};
  CefURLParts parts;
  if (!CefParseURL(url, parts) || !parts.host.length) return {};
  auto origin = CefString(&parts.origin).ToString();
  if (origin.ends_with('/')) origin.pop_back();
  return origin;
}

enum class PaceVariant { Standard, LowLatency, Adaptive, Display };

int DisplayTarget(CefRefPtr<CefFrame> frame) {
  auto browser = frame->GetBrowser();
  if (!browser) return 120;
  auto handle = browser->GetHost()->GetWindowHandle();
  int hz = 0;
#if defined(OS_MAC)
  hz = MonoDisplayHz(handle);
#elif defined(OS_WIN)
  MONITORINFOEXW monitor{};
  monitor.cbSize = sizeof(monitor);
  DEVMODEW mode{};
  mode.dmSize = sizeof(mode);
  if (handle && GetMonitorInfoW(MonitorFromWindow(handle, MONITOR_DEFAULTTONEAREST), &monitor) &&
      EnumDisplaySettingsW(monitor.szDevice, ENUM_CURRENT_SETTINGS, &mode)) {
    hz = static_cast<int>(mode.dmDisplayFrequency);
  }
#endif
  if (hz < 2) return 120;
  return hz < 60 ? 60 : hz > 288 ? 288 : hz;
}

struct SiteSettings {
  DensityController::Mode density;
  int pace;
  PaceVariant variant = PaceVariant::Standard;
};

class SiteProfiles {
 public:
  SiteProfiles() {
    auto folder = DataDirectory();
    if (folder.empty()) return;
    path_ = folder / "site-profiles.txt";
    std::ifstream file(path_);
    std::string line;
    while (std::getline(file, line)) {
      std::istringstream row(line);
      std::string origin, option, extra;
      int mode, hz;
      if (!(row >> origin >> mode >> hz) ||
          ((row >> option) && ((option != "ll" && option != "adaptive" && option != "display") || hz != 240 || (row >> extra))) ||
          origin != SiteOrigin(origin) || mode < DensityController::Native ||
          mode > DensityController::Quality ||
          (hz != 0 && hz != 120 && hz != 240 && hz != 288)) continue;
      auto variant = option == "display" ? PaceVariant::Display :
                     option == "adaptive" ? PaceVariant::Adaptive :
                     option == "ll" ? PaceVariant::LowLatency : PaceVariant::Standard;
      entries_[origin] = {static_cast<DensityController::Mode>(mode), hz, variant};
    }
  }

  const SiteSettings* Find(const std::string& origin) const {
    auto it = entries_.find(origin);
    return it == entries_.end() ? nullptr : &it->second;
  }

  bool Update(const std::string& origin, const SiteSettings* settings) {
    if (origin.empty() || path_.empty()) return false;
    auto next = entries_;
    if (settings) next[origin] = *settings;
    else next.erase(origin);
    auto tmp = path_;
    tmp += ".tmp";
    std::ofstream out(tmp, std::ios::trunc);
    for (const auto& [site, value] : next)
      out << site << '\t' << value.density << '\t' << value.pace
          << (value.variant == PaceVariant::Display ? "\tdisplay" :
              value.variant == PaceVariant::Adaptive ? "\tadaptive" :
              value.variant == PaceVariant::LowLatency ? "\tll" : "") << '\n';
    out.close();
    std::error_code ec;
    if (out) std::filesystem::rename(tmp, path_, ec);
    if (!out || ec) {
      std::filesystem::remove(tmp, ec);
      return false;
    }
    entries_.swap(next);
    return true;
  }

 private:
  std::filesystem::path path_;
  std::map<std::string, SiteSettings> entries_;
};

class PaceKeys : public CefKeyboardHandler {
 public:
  int pace = 0;
  PaceVariant variant = PaceVariant::Standard;

  std::string Label() const {
    if (variant == PaceVariant::Display) return "D " + std::to_string(display_hz_);
    if (variant == PaceVariant::Adaptive) return "P Auto";
    if (variant == PaceVariant::LowLatency) return "P 240 LL";
    return pace ? "P " + std::to_string(pace) : "Pace";
  }

  static PaceVariant Variant(int command) {
    if (command == PaceDisplay) return PaceVariant::Display;
    if (command == PaceAdaptive) return PaceVariant::Adaptive;
    if (command == PaceLowLatency) return PaceVariant::LowLatency;
    return PaceVariant::Standard;
  }

  static int Rate(int command) {
    switch (command) {
      case Pace120: return 120;
      case PaceDisplay:
      case PaceAdaptive:
      case PaceLowLatency:
      case Pace240: return 240;
      case Pace288: return 288;
      default: return 0;
    }
  }

  void Apply(CefRefPtr<CefFrame> frame, int hz, PaceVariant next = PaceVariant::Standard) {
    auto origin = SiteOrigin(frame->GetURL().ToString());
    if (origin.empty() || (!hz && !pace)) return;
    auto value = CefValue::Create();
    value->SetString(origin);
    auto encoded = CefWriteJSON(value, JSON_WRITER_DEFAULT).ToString();
    if (encoded.empty()) return;
    ++generation_;
    // Like Adaptive, Display uses 240 as a profile tag. Resolve the actual
    // target on the current monitor, never from the saved numeric field.
    const bool display = next == PaceVariant::Display;
    display_hz_ = display ? DisplayTarget(frame) : 0;
    frame->ExecuteJavaScript(std::string(kToggleKartPacing) + "(" +
                             std::to_string(display ? display_hz_ : hz ? hz : pace) +
                             (hz ? ",true," : ",false,") + encoded +
                             (display ? ",false,false,true)" :
                              next == PaceVariant::Adaptive ? ",true,true)" :
                              next == PaceVariant::LowLatency ? ",true)" : ")"), {}, 0);
    pace = hz;
    variant = next;
    if (display) Watch(frame);
#if defined(OS_WIN)
    auto view = CefBrowserView::GetForBrowser(frame->GetBrowser());
    auto window = view ? view->GetWindow() : nullptr;
    if (window && window->GetViewForID(CyclePace))
      window->GetViewForID(CyclePace)->AsButton()->AsLabelButton()->SetText(
          Label());
#endif
  }

  void Toggle(CefRefPtr<CefFrame> frame, int hz, PaceVariant next = PaceVariant::Standard) {
    if (pace == hz && variant == next) Apply(frame, 0);
    else Apply(frame, hz, next);
  }

  bool OnPreKeyEvent(CefRefPtr<CefBrowser> browser, const CefKeyEvent& event,
                     CefEventHandle, bool*) override {
    constexpr int modifiers = EVENTFLAG_SHIFT_DOWN | EVENTFLAG_CONTROL_DOWN |
                              EVENTFLAG_ALT_DOWN | EVENTFLAG_COMMAND_DOWN;
    int command;
    switch (event.windows_key_code) {
      case 0x76: command = Pace120; break;  // F7
      case 0x77: command = Pace240; break;  // F8
      case 0x78: command = Pace288; break;  // F9
      default: return false;
    }
    if ((event.modifiers & modifiers) != EVENTFLAG_SHIFT_DOWN ||
        event.focus_on_editable_field)
      return false;
    auto frame = browser->GetMainFrame();
    if (!frame || !frame->IsValid() || SiteOrigin(frame->GetURL().ToString()).empty())
      return false;
    if (event.type == KEYEVENT_RAWKEYDOWN && !(event.modifiers & EVENTFLAG_IS_REPEAT))
      Toggle(frame, Rate(command));
    return true;
  }
 private:
  int display_hz_ = 0;
  unsigned generation_ = 0;

  void Watch(CefRefPtr<CefFrame> frame) {
    CefPostDelayedTask(TID_UI, base::BindOnce(&PaceKeys::Refresh,
                       CefRefPtr<PaceKeys>(this), frame, generation_), 1000);
  }

  void Refresh(CefRefPtr<CefFrame> frame, unsigned generation) {
    if (generation != generation_ || variant != PaceVariant::Display ||
        !frame->IsValid() || !frame->IsMain()) return;
    if (DisplayTarget(frame) != display_hz_) Apply(frame, 240, PaceVariant::Display);
    else Watch(frame);
  }

  IMPLEMENT_REFCOUNTING(PaceKeys);
};

class GameClient : public SimpleHandler {
 public:
  explicit GameClient(CefRefPtr<DensityController> density)
      : SimpleHandler(true), density_(density) {
    auto flags = CefCommandLine::GetGlobalCommandLine();
    if (flags->HasSwitch("auto-dpr")) baseline_ = DensityController::Automatic;
    else if (flags->HasSwitch("low-dpr")) baseline_ = DensityController::Fixed;
    const auto mode = ActiveMode();
    if (IsUncapped(mode))
      pace_keys_ = new PaceKeys();
  }
  bool hud = false;
  SiteProfiles profiles;
  bool profile_error = false;

  void ChangeProfile(CefRefPtr<CefBrowser> browser, bool save) {
    auto frame = browser->GetMainFrame();
    auto origin = SiteOrigin(frame->GetURL().ToString());
    if (origin.empty() || origin != origin_ || browser->IsLoading()) return;
    auto existing = profiles.Find(origin);
    if (!save && !existing) return;
    // Editing scale in Sync must not erase a saved Uncapped target.
    SiteSettings settings{density_->mode(), pace_keys_ ? pace_keys_->pace :
                                           (existing ? existing->pace : 0),
                          pace_keys_ ? pace_keys_->variant :
                          (existing ? existing->variant : PaceVariant::Standard)};
    profile_error = !profiles.Update(origin, save ? &settings : nullptr);
    if (profile_error) {
      std::fputs("Mono: failed to update site profile\n", stderr);
    } else if (save) {
      using_profile_ = true;
    } else {
      using_profile_ = false;
      if (pace_keys_) pace_keys_->Apply(frame, 0);
      density_->Set(browser, baseline_);
    }
    UpdateButtons(browser, origin);
  }

  void UpdateButtons(CefRefPtr<CefBrowser> browser, const std::string& origin) {
#if defined(OS_WIN)
    auto view = CefBrowserView::GetForBrowser(browser);
    auto window = view ? view->GetWindow() : nullptr;
    if (!window || !window->GetViewForID(SaveProfile)) return;
    auto save = window->GetViewForID(SaveProfile)->AsButton()->AsLabelButton();
    save->SetText(profile_error ? "Error" : profiles.Find(origin) ? "Update" : "Profile");
    save->SetEnabled(!origin.empty() && !browser->IsLoading());
    window->GetViewForID(DeleteProfile)->SetEnabled(profiles.Find(origin) && !browser->IsLoading());
    auto cycle = window->GetViewForID(CyclePace)->AsButton()->AsLabelButton();
    cycle->SetEnabled(!origin.empty() && pace_keys_);
    cycle->SetText(pace_keys_ ? pace_keys_->Label() : "Pace");
#endif
  }

  void OnLoadingStateChange(CefRefPtr<CefBrowser> browser, bool loading,
                            bool can_back, bool can_forward) override {
    SimpleHandler::OnLoadingStateChange(browser, loading, can_back, can_forward);
    auto frame = browser->GetMainFrame();
    if (!frame || !frame->IsValid()) return;
    const auto origin = SiteOrigin(frame->GetURL().ToString());
    UpdateButtons(browser, origin);
  }
  PaceKeys* keys() const { return pace_keys_.get(); }
  CefRefPtr<CefKeyboardHandler> GetKeyboardHandler() override { return pace_keys_; }
  void OnLoadStart(CefRefPtr<CefBrowser> browser, CefRefPtr<CefFrame> frame,
                   TransitionType transition) override {
    if (!frame->IsMain()) return;
#if defined(OS_MAC)
    MonoCancelCleanup();
#endif
    history_navigation_ = (transition & TT_FORWARD_BACK_FLAG) != 0;
    density_->Pause();
    hud = false;
    profile_error = false;
    if (pace_keys_) {
      pace_keys_->pace = 0;
      pace_keys_->variant = PaceVariant::Standard;
    }
    origin_ = SiteOrigin(frame->GetURL().ToString());
    auto profile = profiles.Find(origin_);
    if (profile || using_profile_) {
      auto mode = profile ? profile->density : baseline_;
      // Apply the new scale at commit. Start automatic sampling after load.
      if (density_->mode() != mode || DensityController::IsAdaptive(mode))
        density_->Set(browser, mode, false);
    }
    using_profile_ = profile != nullptr;
  }
  void OnLoadError(CefRefPtr<CefBrowser> browser, CefRefPtr<CefFrame> frame,
                   ErrorCode error, const CefString& text, const CefString& failed_url) override {
    if (frame->IsMain()) history_navigation_ = false;
    SimpleHandler::OnLoadError(browser, frame, error, text, failed_url);
  }
  void OnLoadEnd(CefRefPtr<CefBrowser> browser, CefRefPtr<CefFrame> frame, int status) override {
    if (!frame->IsMain() || !frame->IsValid() ||
        SiteOrigin(frame->GetURL().ToString()) != origin_) return;
    // A BFCache hit has no new HTTP response and CEF reports status 0.
    const bool success = (status >= 200 && status < 400) ||
                         (status == 0 && history_navigation_);
    auto profile = profiles.Find(origin_);
    if (profile && !success) {
      density_->Set(browser, baseline_);
    } else {
      if (profile && pace_keys_ && profile->pace) pace_keys_->Apply(frame, profile->pace, profile->variant);
      if (DensityController::IsAdaptive(density_->mode()))
        density_->Set(browser, density_->mode());
    }
    UpdateButtons(browser, origin_);
  }
  bool OnConsoleMessage(CefRefPtr<CefBrowser>, cef_log_severity_t,
                        const CefString& message, const CefString&, int) override {
    if (!std::getenv("MONO_TEST_PROFILE")) return false;
    auto text = message.ToString();
    if (!text.starts_with("ORBIT_RESULT ")) return false;
    std::fprintf(stderr, "%s\n", text.c_str());
    std::fflush(stderr);
    return true;
  }
  void OnFullscreenModeChange(CefRefPtr<CefBrowser> browser, bool full) override {
    auto view = CefBrowserView::GetForBrowser(browser);
    if (view && view->GetWindow()) view->GetWindow()->SetFullscreen(full);
  }
  void OnAddressChange(CefRefPtr<CefBrowser> browser, CefRefPtr<CefFrame> frame,
                       const CefString& url) override {
    if (!frame->IsMain()) return;
#if defined(OS_MAC)
    MonoCancelCleanup();
#endif
    if (std::getenv("MONO_TEST_PROFILE"))
      std::fprintf(stderr, "Main frame: %.24s\n", url.ToString().c_str());
    auto view = CefBrowserView::GetForBrowser(browser);
    if (!view || !view->GetWindow()) return;
    auto window = view->GetWindow();
    auto address = window->GetViewForID(Address);
    if (!address) return;
    auto text = url.ToString();
    if (text.starts_with("data:")) text.clear();
    address->AsTextfield()->SetText(text);
    auto save_view = window->GetViewForID(Save);
    if (!save_view) return;
    auto save = save_view->AsButton()->AsLabelButton();
    save->SetEnabled(!WebURL(text).empty());
    save->SetText(Favorites().count(text) ? "Remove" : "Save");
  }
  bool OnBeforePopup(CefRefPtr<CefBrowser>, CefRefPtr<CefFrame>, int,
                     const CefString&, const CefString&, WindowOpenDisposition,
                     bool, const CefPopupFeatures&, CefWindowInfo&,
                     CefRefPtr<CefClient>&, CefBrowserSettings&,
                     CefRefPtr<CefDictionaryValue>&, bool*) override {
    return true;
  }
 private:
  bool history_navigation_ = false;
  std::string origin_;
  bool using_profile_ = false;
  DensityController::Mode baseline_ = DensityController::Native;
  CefRefPtr<PaceKeys> pace_keys_;
  CefRefPtr<DensityController> density_;
};

class GameView : public CefBrowserViewDelegate {
 public:
  cef_runtime_style_t GetBrowserRuntimeStyle() override {
    return CEF_RUNTIME_STYLE_ALLOY;
  }
 private:
  IMPLEMENT_REFCOUNTING(GameView);
};

#if defined(OS_WIN)
void __cdecl RequestUpdateShutdown() {
  CefPostTask(TID_UI, base::BindOnce([] {
    if (SimpleHandler* handler = SimpleHandler::GetInstance())
      handler->CloseAllBrowsers(false);
  }));
}
#endif

class Shell : public CefWindowDelegate, public CefButtonDelegate,
              public CefTextfieldDelegate {
 public:
  void OnWindowCreated(CefRefPtr<CefWindow> window) override {
    CefBoxLayoutSettings layout;
    layout.horizontal = false;
    auto column = window->SetToBoxLayout(layout);
    auto bar = CefPanel::CreatePanel(this);
#if !defined(OS_MAC)
    // Separate navigation from game controls so Compact keeps a usable address field.
    auto toolbar = CefPanel::CreatePanel(this);
    toolbar->SetID(Toolbar);
    toolbar->SetToBoxLayout(layout);
    toolbar->AddChildView(bar);
#else
    bar->SetID(Toolbar);
#endif
    layout.horizontal = true;
    layout.inside_border_insets = CefInsets(7, 10, 7, 10);
    layout.between_child_spacing = 4;
    auto row = bar->SetToBoxLayout(layout);
    bar->SetBackgroundColor(kPaper);
#if !defined(OS_MAC)
    auto add = [&](int id, const char* title) {
      auto b = CefLabelButton::CreateLabelButton(this, title);
      b->SetID(id);
      b->SetMinimumSize(CefSize(id == Focus || id == Meter || id == Density ? 48 : 64, 34));
      b->SetBackgroundColor(id == Open ? 0xffdce8cf : kPaper);
      b->SetEnabledTextColors(kInk);
      b->SetHorizontalAlignment(CEF_HORIZONTAL_ALIGNMENT_CENTER);
      bar->AddChildView(b);
    };
    add(Library, "Library");
    add(Back, "Back");
    add(Reload, "Reload");
    add(CheckUpdates, "Updates");
    if (!std::getenv("MONO_TEST_PROFILE") &&
        win_sparkle_set_eddsa_public_key(MONO_UPDATE_KEY)) {
      win_sparkle_set_app_details(L"Mono Browser", L"Mono Browser", MONO_VERSION);
      win_sparkle_set_appcast_url(MONO_FEED);
      win_sparkle_set_shutdown_request_callback(RequestUpdateShutdown);
      // Persist the initial opt-out before init, without resetting a saved choice.
      win_sparkle_set_automatic_check_for_updates(win_sparkle_get_automatic_check_for_updates());
      win_sparkle_init();
      updates_ready_ = true;
    }
    bar->GetViewForID(CheckUpdates)->SetEnabled(updates_ready_);
    bar->GetViewForID(CheckUpdates)->AsButton()->SetTooltipText(
        "Check for updates. Updating a portable ZIP installs a separate copy.");
    add(AutoUpdates, updates_ready_ && win_sparkle_get_automatic_check_for_updates()
                         ? "Auto: On" : "Auto: Off");
    bar->GetViewForID(AutoUpdates)->SetEnabled(updates_ready_);
    bar->GetViewForID(AutoUpdates)->AsButton()->SetTooltipText(
        "Automatically check for updates on future launches. You choose when to install.");
#endif
    address_ = CefTextfield::CreateTextfield(this);
    address_->SetID(Address);
    address_->SetPlaceholderText("https://");

    bar->AddChildView(address_);
    row->SetFlexForView(address_, 1);
#if !defined(OS_MAC)
    add(Open, "Play");
    add(Save, "Save");
    bar = CefPanel::CreatePanel(this);
    layout.inside_border_insets = CefInsets(0, 10, 7, 10);
    bar->SetToBoxLayout(layout);
    bar->SetBackgroundColor(kPaper);
    toolbar->AddChildView(bar);
    add(Mode, ModeLabel(ActiveMode()));
    bar->GetViewForID(Mode)->AsButton()->SetTooltipText(
        "화면 동기화 / 제한 해제 전환 · 앱을 완전히 종료하고 다시 열면 적용됩니다.");
    add(Density, "DPR");
    bar->GetViewForID(Density)->AsButton()->SetTooltipText(
        "창 크기를 유지하고 페이지 픽셀 배율을 0.675로 설정합니다. 다시 누르면 원래 배율로 돌아갑니다.");
    add(AutoDensity, "Auto");
    bar->GetViewForID(AutoDensity)->AsButton()->SetTooltipText(
        "자동 배율 1 → 0.85 → 0.675 · 다시 누르면 기본 배율로 돌아갑니다.");
    add(CyclePace, "Pace");
    bar->GetViewForID(CyclePace)->AsButton()->SetTooltipText("Uncapped: 120 / 240 / 240 LL / 288 / Adaptive / Display / Off");
    add(SaveProfile, "Profile");
    bar->GetViewForID(SaveProfile)->AsButton()->SetTooltipText("Save scale and Pace for this site");
    add(DeleteProfile, "Clear");
    bar->GetViewForID(DeleteProfile)->AsButton()->SetTooltipText("Delete this site's performance settings");
    add(Compact, "Compact");
    bar->GetViewForID(Compact)->AsButton()->SetTooltipText(
        "창 모드에서 게임 영역을 864×486으로 조정합니다. Restore로 이전 창 크기로 돌아갑니다.");
    add(Meter, "HUD");
    add(Benchmark, "Orbit");
    add(Audio, "Mute");
    add(Focus, "F11");
    window->AddChildView(toolbar);
#else
    window->AddChildView(bar);
#endif
    std::string start;
    auto flags = CefCommandLine::GetGlobalCommandLine();
    if (flags->HasSwitch("url")) {
      auto url = WebURL(flags->GetSwitchValue("url").ToString());
      if (!url.empty()) start = url;
    }
    if (flags->HasSwitch("orbit")) start = kOrbit;
    if (std::getenv("MONO_TEST_PROFILE") && flags->HasSwitch("mono-benchmark"))
      start = std::string(kOrbit) + "#auto";
    if (start.empty()) start = Home();
    client_ = new GameClient(density_);
    view_ = CefBrowserView::CreateBrowserView(client_, start,
                  CefBrowserSettings(), nullptr, nullptr, new GameView());
    window->AddChildView(view_);
    column->SetFlexForView(view_, 1);
    view_->SetPreferAccelerators(true);
    window->SetAccelerator(Focus, 0x7A, false, false, false, true);
    window->SetTitle("Mono Browser");
    current_shell = this;
    window->Show();
    if (flags->HasSwitch("compact")) ToggleCompact(window);
    if (flags->HasSwitch("auto-dpr")) ToggleDensity(DensityController::Automatic);
    else if (flags->HasSwitch("low-dpr")) ToggleDensity(DensityController::Fixed);
    address_->RequestFocus();
  }

  void OnWindowFullscreenTransition(CefRefPtr<CefWindow> window, bool completed) override {
    if (!completed || !view_ || !window) return;
    auto toolbar = window->GetViewForID(Toolbar);
    if (!toolbar) return;
    toolbar->SetVisible(!window->IsFullscreen());
    window->Layout();
    view_->RequestFocus();
  }

  bool OnAccelerator(CefRefPtr<CefWindow> window, int command) override {
    if (command != Focus) return false;
    window->SetFullscreen(!window->IsFullscreen());
    return true;
  }

  void ToggleDensity(DensityController::Mode requested) {
    auto browser = view_->GetBrowser();
    if (!browser) return;
    auto next = density_->mode() == requested ? DensityController::Native : requested;
    density_->Set(browser, next);
    view_->RequestFocus();
  }

  void ToggleCompact(CefRefPtr<CefWindow> window) {
    if (window->IsFullscreen() || window->IsMaximized()) return;
    auto button = window->GetViewForID(Compact);
    if (restore_bounds_.width > 0) {
      window->SetBounds(restore_bounds_);
      restore_bounds_ = CefRect();
      if (button) button->AsButton()->AsLabelButton()->SetText("Compact");
    } else {
      // Compute the frame and toolbar overhead in DIPs on this platform.
      window->Layout();
      const auto game = view_->GetSize();
      if (game.width <= 0 || game.height <= 0) return;
      restore_bounds_ = window->GetBounds();
      auto target = restore_bounds_;
      target.width += 864 - game.width;
      target.height += 486 - game.height;
      target.x += (restore_bounds_.width - target.width) / 2;
      target.y += (restore_bounds_.height - target.height) / 2;
      window->SetBounds(target);
      if (button) button->AsButton()->AsLabelButton()->SetText("Restore");
    }
    window->Layout();
    view_->RequestFocus();
  }

  void Navigate() {
    auto browser = view_ ? view_->GetBrowser() : nullptr;
    auto frame = browser ? browser->GetMainFrame() : nullptr;
    if (!address_ || !frame || !frame->IsValid()) return;
    auto url = WebURL(address_->GetText().ToString());
    if (url.empty()) {
      address_->SelectAll(false);
      address_->RequestFocus();
      return;
    }
    frame->LoadURL(url);
    view_->RequestFocus();
  }

  using CefWindowDelegate::OnKeyEvent;
  bool OnKeyEvent(CefRefPtr<CefTextfield>, const CefKeyEvent& event) override {
    if (event.windows_key_code != 13 || event.type != KEYEVENT_RAWKEYDOWN)
      return false;
    Navigate();
    return true;
  }

  static RenderMode ChosenMode(int command) {
    switch (command) {
      case ChooseUncapped: return RenderMode::Uncapped;
      case ChooseUncapped1x: return RenderMode::Uncapped1x;
      case ChoosePipeline: return RenderMode::Pipeline1x;
      case ChooseSync1x: return RenderMode::Sync1x;
      default: return RenderMode::Sync;
    }
  }

  static DensityController::Mode ScaleFor(int command) {
    switch (command) {
      case PresetQuality:
      case Scale150: return DensityController::High;
      case PresetBalanced:
      case Scale125: return DensityController::Balanced;
      case PresetPerformance:
      case Scale100: return DensityController::One;
      default: return DensityController::Native;
    }
  }

  static PaceVariant PresetPace(int command) {
    return command == PresetQuality ? PaceVariant::Display : PaceVariant::LowLatency;
  }

  MenuState State(int command) {
    MenuState state;
    auto browser = view_ ? view_->GetBrowser() : nullptr;
    auto window = view_ ? view_->GetWindow() : nullptr;
    auto frame = browser ? browser->GetMainFrame() : nullptr;
    if (!client_ || !frame || !frame->IsValid() || !window) {
      state.enabled = false;
      return state;
    }
    switch (command) {
      case HeroVelocity:
      case HeroApex:
      case HeroOrbit:
        state.checked = SavedHero() == command;
        break;
      case Address:
      case Open:
        state.enabled = !window->IsFullscreen();
        break;
#if defined(OS_MAC)
      case BackgroundCleanup:
        state.checked = BackgroundCleanupSelected();
        break;
      case CollectMemory: {
        const auto url = frame->GetURL().ToString();
        state.enabled = !browser->IsLoading() &&
                        (url.starts_with("https://") || url.starts_with("http://"));
        break;
      }
      case LargeHeap: {
        const auto flags = CefCommandLine::GetGlobalCommandLine();
        const bool active = flags->GetSwitchValue("js-flags").ToString() == kLargeHeapFlag;
        state.checked = LargeHeapSelected();
        state.title = MenuText("V8 64 MiB (실험)", "V8 64 MiB (Experimental)");
        if (active != state.checked)
          state.title += state.checked ? MenuText(" · 재시작 후 켜짐", " · On After Restart") : MenuText(" · 이번 실행만 켜짐", " · On for This Session Only");
        break;
      }
#endif
      case SaveProfile:
      case DeleteProfile: {
        const auto origin = SiteOrigin(frame->GetURL().ToString());
        const auto saved = client_->profiles.Find(origin);
        state.enabled = !origin.empty() && !browser->IsLoading() && (command == SaveProfile || saved);
        if (command == SaveProfile) {
          state.checked = saved != nullptr;
          state.title = client_->profile_error ? MenuText("저장 오류 · 사이트 설정 다시 저장", "Save Failed · Retry Saving Site Settings") :
                                                MenuText("이 사이트에 성능 설정 저장", "Save Performance Settings for This Site");
        }
        break;
      }
      case Back: state.enabled = browser->CanGoBack(); break;
      case Save: {
        auto url = WebURL(frame->GetURL().ToString());
        state.enabled = !url.empty();
        state.title = state.enabled && Favorites().count(url)
                          ? MenuText("즐겨찾기에서 삭제", "Remove from Favorites") : MenuText("즐겨찾기에 추가", "Add to Favorites");
        break;
      }
      case Focus: state.checked = window->IsFullscreen(); break;
      case Compact:
        state.enabled = !window->IsFullscreen() && !window->IsMaximized();
        state.title = restore_bounds_.width > 0 ? MenuText("창 크기 복원", "Restore Window Size") : MenuText("작은 창 (864 × 486)", "Compact Window (864 × 486)");
        break;
      case Audio: state.checked = browser->GetHost()->IsAudioMuted(); break;
      case Meter: state.checked = client_->hud; break;
      case PresetQuality:
      case PresetBalanced:
      case PresetPerformance: {
        auto keys = client_->keys();
        state.enabled = keys && !browser->IsLoading() &&
                        !SiteOrigin(frame->GetURL().ToString()).empty();
        state.checked = state.enabled && density_->mode() == ScaleFor(command) &&
                        keys->pace == 240 && keys->variant == PresetPace(command);
        break;
      }
      case ScaleDefault:
      case Scale100:
      case Scale125:
      case Scale150:
        state.checked = density_->mode() == ScaleFor(command);
        break;
      case MediumDensity: state.checked = density_->mode() == DensityController::Medium; break;
      case Density: state.checked = density_->mode() == DensityController::Fixed; break;
      case AutoQuality:
        state.checked = density_->mode() == DensityController::Quality;
        state.title = MenuText("자동 화질 (실험)", "Auto Quality (Experimental)");
        if (state.checked) {
          const auto ratio = density_->ratio();
          state.title += ratio == 1.5 ? MenuText(" · 1.5배", " · 1.5x") :
                         ratio == 1.25 ? MenuText(" · 1.25배", " · 1.25x") :
                         ratio == 1 ? MenuText(" · 1배", " · 1x") : MenuText(" · 0.85배", " · 0.85x");
        }
        break;
      case AutoDensity:
        state.checked = density_->mode() == DensityController::Automatic;
        state.title = MenuText("자동 배율", "Auto Scale");
        if (state.checked)
          state.title += density_->ratio() == 1 ? " (1x)" :
                         density_->ratio() == 0.85 ? " (0.85x)" : " (0.675x)";
        break;
      case ChooseSync:
      case ChooseUncapped:
      case ChooseUncapped1x:
      case ChoosePipeline:
      case ChooseSync1x: {
        const auto mode = ChosenMode(command);
        state.checked = SavedMode() == mode;
        state.title = ModeLabel(mode);
        if (mode == ActiveMode() && !state.checked) state.title += MenuText(" (현재)", " (Current)");
        if (mode != ActiveMode() && state.checked) state.title += MenuText(" (재시작 필요)", " (Restart Required)");
        break;
      }
      case Pace120:
      case PaceDisplay:
      case PaceAdaptive:
      case PaceLowLatency:
      case Pace288:
      case Pace240: {
        auto keys = client_->keys();
        state.enabled = keys && !SiteOrigin(frame->GetURL().ToString()).empty();
        state.checked = state.enabled && keys->pace == PaceKeys::Rate(command) &&
                        keys->variant == PaceKeys::Variant(command);
        break;
      }
    }
    return state;
  }

  void OnButtonPressed(CefRefPtr<CefButton> button) override {
    Execute(button->GetID(), button);
  }

  void Execute(int command, CefRefPtr<CefButton> button = nullptr) {
#if defined(OS_WIN)
    if (command == AutoUpdates && button && updates_ready_) {
      win_sparkle_set_automatic_check_for_updates(!win_sparkle_get_automatic_check_for_updates());
      button->AsLabelButton()->SetText(
          win_sparkle_get_automatic_check_for_updates() ? "Auto: On" : "Auto: Off");
      return;
    }
    if (command == CheckUpdates) {
      if (updates_ready_) win_sparkle_check_update_with_ui();
      return;
    }
#endif
    if (!view_ || !view_->GetBrowser() || !view_->GetWindow()) return;
    auto browser = view_->GetBrowser();
    auto frame = browser->GetMainFrame();
    if (!client_ || !frame || !frame->IsValid()) return;
    auto window = view_->GetWindow();
    switch (command) {
#if defined(OS_MAC)
      case HeroVelocity:
      case HeroApex:
      case HeroOrbit: {
        std::ofstream file(HeroPath());
        file << (command == HeroApex ? "apex" : command == HeroOrbit ? "orbit" : "velocity") << '\n';
        file.close();
        if (!file) std::fputs("Mono: failed to save start image\n", stderr);
        else if (frame->GetURL().ToString().starts_with(kHomePrefix)) frame->LoadURL(Home());
        break;
      }
      case BackgroundCleanup: {
        MonoCancelCleanup();
        const bool enable = !BackgroundCleanupSelected();
        std::ofstream file(CleanupPath());
        file << (enable ? "on" : "off") << '\n';
        file.close();
        if (!file) std::fputs("Mono: failed to save background cleanup setting\n", stderr);
        break;
      }
      case CollectMemory:
        MonoCancelCleanup();
        if (!browser->GetHost()->ExecuteDevToolsMethod(0, "HeapProfiler.collectGarbage", nullptr))
          std::fputs("Mono: failed to request garbage collection\n", stderr);
        break;
      case LargeHeap: {
        const bool enable = !LargeHeapSelected();
        std::ofstream file(HeapPath());
        file << (enable ? "64" : "default") << '\n';
        file.close();
        if (!file) std::fputs("Mono: failed to save V8 setting\n", stderr);
        break;
      }
#endif
      case Address:
        address_->RequestFocus();
        address_->SelectAll(false);
        break;
      case Pace120:
      case PaceDisplay:
      case PaceAdaptive:
      case PaceLowLatency:
      case Pace288:
      case Pace240:
      case CyclePace:
        if (auto keys = client_->keys(); keys && !SiteOrigin(frame->GetURL().ToString()).empty()) {
          if (command == CyclePace) {
            if (keys->variant == PaceVariant::Display)
              keys->Apply(frame, 0);
            else if (keys->variant == PaceVariant::Adaptive)
              keys->Apply(frame, 240, PaceVariant::Display);
            else if (keys->pace == 288)
              keys->Apply(frame, 240, PaceVariant::Adaptive);
            else if (keys->pace == 240 && keys->variant == PaceVariant::Standard)
              keys->Apply(frame, 240, PaceVariant::LowLatency);
            else
              keys->Apply(frame, keys->pace == 0 ? 120 : keys->pace == 120 ? 240 : 288);
          } else {
            keys->Toggle(frame, PaceKeys::Rate(command), PaceKeys::Variant(command));
          }
          client_->UpdateButtons(browser, SiteOrigin(frame->GetURL().ToString()));
          view_->RequestFocus();
        }
        break;
      case SaveProfile:
      case DeleteProfile:
        client_->ChangeProfile(browser, command == SaveProfile);
        break;
      case Focus: OnAccelerator(window, Focus); break;
      case Compact: ToggleCompact(window); break;
      case PresetQuality:
      case PresetBalanced:
      case PresetPerformance: {
        const auto state = State(command);
        if (!state.enabled || state.checked) break;
        const auto mode = ScaleFor(command);
        if (density_->mode() != mode) density_->Set(browser, mode);
        if (density_->mode() == mode)
          client_->keys()->Apply(frame, 240, PresetPace(command));
        view_->RequestFocus();
        break;
      }
      case ScaleDefault:
      case Scale100:
      case Scale125:
      case Scale150:
        if (density_->mode() != ScaleFor(command))
          density_->Set(browser, ScaleFor(command));
        view_->RequestFocus();
        break;
      case MediumDensity: ToggleDensity(DensityController::Medium); break;
      case Density: ToggleDensity(DensityController::Fixed); break;
      case AutoQuality: ToggleDensity(DensityController::Quality); break;
      case AutoDensity: ToggleDensity(DensityController::Automatic); break;
      case ChooseSync:
      case ChooseUncapped:
      case ChooseUncapped1x:
      case ChoosePipeline:
      case ChooseSync1x:
      case Mode: {
        const auto next = command == Mode ? NextMode(SavedMode()) : ChosenMode(command);
        std::ofstream file(ModePath());
        file << (next == RenderMode::Pipeline1x ? "pipeline-1x" :
                 next == RenderMode::Sync1x ? "sync-1x" :
                 next == RenderMode::Uncapped1x ? "uncapped-1x" :
                 next == RenderMode::Uncapped ? "uncapped" : "sync") << '\n';
        file.close();
        if (!file) std::fputs("Mono: failed to save rendering mode\n", stderr);
        std::string label = ModeLabel(next);
        if (next != ActiveMode()) label += " (재시작)";
        if (button) button->AsLabelButton()->SetText(file ? label : "Error");
        window->Layout();
        view_->RequestFocus();
        break;
      }
      case Audio: {
        const bool muted = !browser->GetHost()->IsAudioMuted();
        browser->GetHost()->SetAudioMuted(muted);
        if (button) button->AsLabelButton()->SetText(muted ? "Unmute" : "Mute");
        view_->RequestFocus();
        break;
      }
      case Benchmark: frame->LoadURL(kOrbit); break;
      case Library: frame->LoadURL(Home()); break;
      case Back: browser->GoBack(); break;
      case Reload: browser->Reload(); break;
      case Open: Navigate(); break;
      case Save: {
        auto url = WebURL(frame->GetURL().ToString());
        if (url.empty()) break;
        auto saved = Favorites();
        if (!saved.erase(url)) saved.insert(url);
        std::ofstream file(SavePath());
        for (const auto& item : saved) file << item << '\n';
        file.close();
        if (!file) std::fputs("Mono: failed to save favorites\n", stderr);
        if (button) button->AsLabelButton()->SetText(!file ? "Error" :
                                        saved.count(url) ? "Remove" : "Save");
        break;
      }
      case Meter:
        client_->hud = !client_->hud;
        frame->ExecuteJavaScript(std::string(R"JS((show=>{
          const id='__mono_frame_meter';
          const old=document.querySelector('[data-mono-meter]');
          if(!show){old?.remove();return}
          if(old)return;
          const hud=document.createElement('div');
          hud.id=id;hud.dataset.monoMeter='1';
          hud.style.cssText='position:fixed;top:12px;left:50%;transform:translateX(-50%);white-space:pre-wrap;width:max-content;max-width:calc(100vw - 48px);text-align:center;padding:8px 12px;background:#151812;color:#e3ffbd;z-index:2147483647;font:600 13px monospace;pointer-events:none';
          (document.fullscreenElement||document.documentElement).append(hud);
          function move(){
            if(hud.isConnected)(document.fullscreenElement||document.documentElement).append(hud);
          }
          document.addEventListener('fullscreenchange',move);
          // Store timing only. Never read or retain the pressed key.
          // One bin per displayed tenth of a millisecond, including 1000 ms.
          const bins=new Uint32Array(10001);
          let previous, start, count=0, peak=0, input, dispatch, inputTime=0, inputKind;
          function reset(t){
            bins.fill(0,0,Math.round(peak*10)+1);
            count=peak=0;
            start=t;
          }
          function onInput(event){
            if(event.repeat || event.isComposing || !event.isTrusted || event.target.isContentEditable ||
               /^(INPUT|TEXTAREA|SELECT)$/.test(event.target.tagName))return;
            const kind=event.type==='mousedown' ? 'Mouse' : 'Key';
            const stamp=event.timeStamp, arrival=performance.now();
            if(!Number.isFinite(stamp) || stamp>arrival)return;
            requestAnimationFrame(()=>{
              inputKind=kind;
              inputTime=performance.now();
              input=inputTime-stamp;
              dispatch=arrival-stamp;
            });
          }
          addEventListener('keydown',onInput,{capture:true,passive:true});
          addEventListener('mousedown',onInput,{capture:true,passive:true});
          function cleanup(){
            hud.remove();
            document.removeEventListener('fullscreenchange',move);
            removeEventListener('keydown',onInput,true);
            removeEventListener('mousedown',onInput,true);
            removeEventListener('pagehide',cleanup);
          }
          addEventListener('pagehide',cleanup);
          function tick(t){
            if(!hud.isConnected)return cleanup();
            if(previous===undefined || t-previous>1000){
              reset(t);
            }else if(t>previous){
              const delta=t-previous;
              bins[Math.round(delta*10)]++;
              count++;
              if(delta>peak)peak=delta;
            }
            previous=t;
            if(t-start>=1000 && count){
              // Walk the histogram once from the slow end. Include only the
              // required part of the cutoff bin when several intervals tie.
              const slowCount=Math.ceil(count/100);
              let rank=count-Math.ceil(count*.95)+1, bin=Math.round(peak*10);
              let remaining=slowCount, slowSum=0;
              for(;bin>=0;bin--){
                if(!bins[bin])continue;
                const take=Math.min(remaining,bins[bin]);
                slowSum+=take*bin;
                remaining-=take;
                rank-=bins[bin];
                if(rank<=0)break;
              }
              const low=slowSum ? Math.round(10000*slowCount/slowSum) : '–';
              const p95=bin/10;
              const rate=Math.round(count*1000/(t-start));
              const latency=input>=0 && t-inputTime<3000 ?
                '   '+inputKind+'→rAF '+input.toFixed(1)+' ms (DOM '+dispatch.toFixed(1)+
                ' + Wait '+(input-dispatch).toFixed(1)+')' : '';
              hud.textContent=rate+' rAF/s   1% Low '+low+'   P95 '+p95.toFixed(1)+' ms   Max '+
                peak.toFixed(1)+' ms'+latency;
              hud.style.color=peak>33.33?'#ffd297':'#e3ffbd';
              reset(t);
            }
            requestAnimationFrame(tick);
          }
          requestAnimationFrame(tick);
        }))JS") + (client_->hud ? "(true)" : "(false)"), "", 1);
        view_->RequestFocus();
        break;
    }
  }

  bool CanClose(CefRefPtr<CefWindow>) override {
    return !view_ || !view_->GetBrowser() ||
           view_->GetBrowser()->GetHost()->TryCloseBrowser();
  }
  void OnWindowDestroyed(CefRefPtr<CefWindow>) override {
#if defined(OS_WIN)
    if (updates_ready_) win_sparkle_cleanup();
#endif
#if defined(OS_MAC)
    MonoCancelCleanup();
#endif
    if (current_shell == this) current_shell = nullptr;
    density_->Stop();
    client_ = nullptr;
    view_ = nullptr;
    address_ = nullptr;
  }
  CefSize GetPreferredSize(CefRefPtr<CefView> view) override {
    return view->AsPanel() && view->AsPanel()->AsWindow() ? CefSize(1280, 800) : CefSize();
  }
  cef_runtime_style_t GetWindowRuntimeStyle() override {
    return CEF_RUNTIME_STYLE_ALLOY;
  }
 private:
  CefRefPtr<DensityController> density_ = new DensityController();
#if defined(OS_WIN)
  bool updates_ready_ = false;
#endif
  CefRect restore_bounds_;
  CefRefPtr<CefBrowserView> view_;
  CefRefPtr<GameClient> client_;
  CefRefPtr<CefTextfield> address_;
  IMPLEMENT_REFCOUNTING(Shell);
};
}  // namespace

mono::MenuState mono::Status(int command) {
  if (current_shell) return current_shell->State(command);
  MenuState state;
  state.enabled = false;
  return state;
}

void mono::Perform(int command) {
  if (current_shell && current_shell->State(command).enabled)
    current_shell->Execute(command);
}

#if defined(OS_WIN)
bool ConfigureMonoProfile(CefSettings& settings) {
  auto root = DataDirectory();
  if (root.empty()) return false;
  if (!std::getenv("MONO_TEST_PROFILE")) root /= "CEF";
  CefString(&settings.root_cache_path) = root.wstring();
  CefString(&settings.cache_path) = root.wstring();
  return true;
}
#endif

SimpleApp::SimpleApp() = default;
void SimpleApp::OnBeforeCommandLineProcessing(
    const CefString& process_type, CefRefPtr<CefCommandLine> command_line) {
  if (!process_type.empty()) return;
#if defined(OS_MAC)
  if (!command_line->HasSwitch("js-flags") && LargeHeapSelected())
    command_line->AppendSwitchWithValue("js-flags", kLargeHeapFlag);
#endif
  const auto mode = SavedMode();
  if ((mode == RenderMode::Uncapped1x || mode == RenderMode::Sync1x ||
       mode == RenderMode::Pipeline1x) &&
      !command_line->HasSwitch("force-device-scale-factor")) {
    command_line->AppendSwitchWithValue("force-device-scale-factor", "1");
  }
  // A launch-time scale override takes precedence over a saved 1x preset.
  if (mode == RenderMode::Pipeline1x &&
      command_line->GetSwitchValue("force-device-scale-factor") == "1") {
    command_line->AppendSwitch(kPipelineSwitch);
  }
  if (IsUncapped(mode)) {
    command_line->AppendSwitch("disable-frame-rate-limit");
  }
}

void SimpleApp::OnContextInitialized() {
  CefWindow::CreateTopLevelWindow(new Shell());
}
CefRefPtr<CefClient> SimpleApp::GetDefaultClient() {
  return SimpleHandler::GetInstance();
}
