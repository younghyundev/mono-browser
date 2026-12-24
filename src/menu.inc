int MonoDisplayHz(void* handle) {
  NSView* view = (__bridge NSView*)handle;
  if (@available(macOS 12.0, *)) {
    return static_cast<int>(view.window.screen.maximumFramesPerSecond);
  }
  return 0;
}

// AppKit and CEF navigation callbacks run on the same main thread.
static NSTimer* monoCleanupTimer;
static bool monoAway;

static void CleanupTestEvent(const char* event) {
  if (std::getenv("MONO_TEST_PROFILE"))
    std::fprintf(stderr, "Mono background cleanup: %s\n", event);
}

void MonoCancelCleanup() {
  if (monoCleanupTimer) CleanupTestEvent("cancelled");
  [monoCleanupTimer invalidate];
  monoCleanupTimer = nil;
}

static void MonoBeginAbsence() {
  if (monoAway) return;
  monoAway = true;
  if (!mono::Status(mono::BackgroundCleanup).checked ||
      !mono::Status(mono::CollectMemory).enabled) return;
  CleanupTestEvent("scheduled");
  monoCleanupTimer = [NSTimer scheduledTimerWithTimeInterval:60.0 repeats:NO block:^(NSTimer* timer) {
    if (timer != monoCleanupTimer) return;
    monoCleanupTimer = nil;
    if (monoAway && !NSApp.active && mono::Status(mono::BackgroundCleanup).checked &&
        mono::Status(mono::CollectMemory).enabled) {
      CleanupTestEvent("requested");
      mono::Perform(mono::CollectMemory);
    }
  }];
}

- (void)applicationDidResignActive:(NSNotification*)note {
  MonoBeginAbsence();
}

- (void)applicationDidHide:(NSNotification*)note {
  MonoBeginAbsence();
}

- (void)applicationWillUnhide:(NSNotification*)note {
  monoAway = false;
  MonoCancelCleanup();
}

- (void)applicationWillBecomeActive:(NSNotification*)note {
  monoAway = false;
  MonoCancelCleanup();
}

- (void)applicationWillResignActive:(NSNotification*)note {
  game_focus::Stop();
}

- (void)applicationDidBecomeActive:(NSNotification*)note {
  if (game_focus::requested) game_focus::requested = game_focus::Start();
}

- (void)toggleGameFocus:(NSMenuItem*)item {
  if (game_focus::requested) {
    game_focus::requested = false;
    game_focus::Stop();
    return;
  }
  if (!NSApp.active) return;
  game_focus::requested = game_focus::Start();
  if (game_focus::requested) return;
  NSAlert* alert = [[NSAlert alloc] init];
  alert.messageText = mono::koreanMenu ? @"게임 집중 모드를 켤 수 없습니다" : @"Game Focus Mode is off";
  alert.informativeText = mono::koreanMenu
      ? @"시스템 설정 → 개인정보 보호 및 보안 → 손쉬운 사용에서 Mono Browser를 허용한 뒤 다시 시도하세요."
      : @"Allow Mono Browser in System Settings → Privacy & Security → Accessibility, then try again.";
  [alert runModal];
}

- (void)monoCommand:(NSMenuItem*)item {
  mono::Perform((int)item.tag);
}

static SPUStandardUpdaterController* monoUpdater;

- (void)toggleUpdateChecks:(NSMenuItem*)item {
  SPUUpdater* updater = monoUpdater.updater;
  updater.automaticallyChecksForUpdates = !updater.automaticallyChecksForUpdates;
}

- (BOOL)validateMenuItem:(NSMenuItem*)item {
  if (item.action == @selector(toggleUpdateChecks:)) {
    item.state = monoUpdater.updater.automaticallyChecksForUpdates ? NSControlStateValueOn : NSControlStateValueOff;
    return monoUpdater != nil;
  }
  if (item.action == @selector(toggleGameFocus:)) {
    item.state = game_focus::requested ? NSControlStateValueOn : NSControlStateValueOff;
    return YES;
  }
  if (item.action != @selector(monoCommand:)) return YES;
  auto state = mono::Status((int)item.tag);
  item.state = state.checked ? NSControlStateValueOn : NSControlStateValueOff;
  if (!state.title.empty())
    item.title = [NSString stringWithUTF8String:state.title.c_str()];
  return state.enabled;
}

- (void)createApplication:(id)object {
  NSArray<NSString*>* languages = [NSBundle preferredLocalizationsFromArray:@[@"en", @"ko"]
                                                           forPreferences:NSLocale.preferredLanguages];
  mono::koreanMenu = [languages.firstObject isEqualToString:@"ko"];
  auto text = ^NSString*(NSString* ko, NSString* en) {
    return mono::koreanMenu ? ko : en;
  };
  NSMenu* bar = [[NSMenu alloc] init];
  auto menu = ^NSMenu*(NSMenu* parent, NSString* title) {
    NSMenu* child = [[NSMenu alloc] initWithTitle:title];
    [parent addItemWithTitle:title action:nil keyEquivalent:@""].submenu = child;
    return child;
  };
  auto add = ^(NSMenu* parent, NSString* title, int command, NSString* key) {
    NSMenuItem* item = [parent addItemWithTitle:title action:@selector(monoCommand:)
                                  keyEquivalent:key];
    item.target = self;
    item.tag = command;
  };
  NSMenu* appMenu = menu(bar, @"Mono Browser");
  if (!std::getenv("MONO_TEST_PROFILE")) {
    monoUpdater = [[SPUStandardUpdaterController alloc] initWithStartingUpdater:YES
        updaterDelegate:nil userDriverDelegate:nil];
  }
  [appMenu addItemWithTitle:text(@"업데이트 확인…", @"Check for Updates…")
                     action:@selector(checkForUpdates:) keyEquivalent:@""].target = monoUpdater;
  [appMenu addItemWithTitle:text(@"자동으로 업데이트 확인", @"Automatically Check for Updates")
                     action:@selector(toggleUpdateChecks:) keyEquivalent:@""].target = self;
  [appMenu addItem:[NSMenuItem separatorItem]];
  [appMenu addItemWithTitle:text(@"Mono Browser 가리기", @"Hide Mono Browser") action:@selector(hide:) keyEquivalent:@"h"];
  [appMenu addItem:[NSMenuItem separatorItem]];
  [appMenu addItemWithTitle:text(@"Mono Browser 종료", @"Quit Mono Browser") action:@selector(terminate:) keyEquivalent:@"q"];

  NSMenu* edit = menu(bar, text(@"편집", @"Edit"));
  [edit addItemWithTitle:text(@"실행 취소", @"Undo") action:@selector(undo:) keyEquivalent:@"z"];
  [edit addItemWithTitle:text(@"다시 실행", @"Redo") action:@selector(redo:) keyEquivalent:@"Z"];
  [edit addItem:[NSMenuItem separatorItem]];
  [edit addItemWithTitle:text(@"오려두기", @"Cut") action:@selector(cut:) keyEquivalent:@"x"];
  [edit addItemWithTitle:text(@"복사", @"Copy") action:@selector(copy:) keyEquivalent:@"c"];
  [edit addItemWithTitle:text(@"붙여넣기", @"Paste") action:@selector(paste:) keyEquivalent:@"v"];
  [edit addItemWithTitle:text(@"모두 선택", @"Select All") action:@selector(selectAll:) keyEquivalent:@"a"];

  NSMenu* go = menu(bar, text(@"이동", @"Go"));
  add(go, text(@"주소창 선택", @"Select Address"), mono::Address, @"l");
  add(go, text(@"입력한 주소 열기", @"Open Entered Address"), mono::Open, @"");
  add(go, text(@"뒤로", @"Back"), mono::Back, @"[");
  add(go, text(@"새로고침", @"Reload"), mono::Reload, @"r");
  [go addItem:[NSMenuItem separatorItem]];
  add(go, text(@"라이브러리", @"Library"), mono::Library, @"");
  add(go, text(@"즐겨찾기에 추가", @"Add to Favorites"), mono::Save, @"d");

  NSMenu* view = menu(bar, text(@"보기", @"View"));
  add(view, text(@"전체 화면 전환 (F11)", @"Toggle Full Screen (F11)"), mono::Focus, @"");
  add(view, text(@"작은 창 (864 × 486)", @"Compact Window (864 × 486)"), mono::Compact, @"");
  add(view, text(@"성능 표시 (HUD)", @"Performance HUD"), mono::Meter, @"");
  add(view, text(@"음소거", @"Mute"), mono::Audio, @"m");
  view.itemArray.lastObject.keyEquivalentModifierMask =
      NSEventModifierFlagCommand | NSEventModifierFlagShift;

  NSMenu* hero = menu(view, text(@"시작 화면", @"Start Screen"));
  add(hero, text(@"흑백 광선", @"Monochrome Rays"), mono::HeroVelocity, @"");
  add(hero, text(@"붉은 서킷", @"Red Circuit"), mono::HeroApex, @"");
  add(hero, text(@"푸른 크롬", @"Blue Chrome"), mono::HeroOrbit, @"");

  NSMenu* game = menu(bar, text(@"게임", @"Game"));
  NSMenuItem* focusMode = [game addItemWithTitle:text(@"게임 집중 모드", @"Game Focus Mode")
                                           action:@selector(toggleGameFocus:) keyEquivalent:@""];
  focusMode.target = self;
  focusMode.toolTip = text(@"Mono 사용 중 ⌃↑, ⌃←, ⌃→를 일반 방향키로 전달합니다. 손쉬운 사용 권한이 필요합니다.",
                           @"Send ⌃↑, ⌃← and ⌃→ as plain arrows while Mono is active. Requires Accessibility access.");
  [game addItem:[NSMenuItem separatorItem]];
  NSMenu* render = menu(game, text(@"렌더링 모드 (재시작 후 적용)", @"Rendering Mode (Restart Required)"));
  add(render, text(@"수직 동기화", @"Sync"), mono::ChooseSync, @"");
  add(render, text(@"프레임 제한 해제", @"Uncapped"), mono::ChooseUncapped, @"");
  add(render, text(@"프레임 제한 해제 1배", @"Uncapped 1x"), mono::ChooseUncapped1x, @"");
  add(render, text(@"프레임 제한 해제 1배 + 전체 합성 (실험)", @"Uncapped 1x + Full Pipeline (Experimental)"),
      mono::ChoosePipeline, @"");
  render.itemArray.lastObject.toolTip = text(
      @"CPU 사용량과 전력 소모가 크게 늘 수 있습니다. 재시작 후 모든 사이트에 적용됩니다.",
      @"May significantly increase CPU and power use. Applies to all sites after restart.");
  add(render, text(@"수직 동기화 1배", @"Sync 1x"), mono::ChooseSync1x, @"");
  NSMenu* presets = menu(game, text(@"성능 프리셋", @"Performance Presets"));
  game.itemArray.lastObject.toolTip = text(
      @"프레임 제한 해제 모드에서 게임 페이지를 열고 선택하세요.",
      @"Open a game page in an Uncapped mode to apply a preset.");
  add(presets, text(@"최상 화질", @"Best Quality"), mono::PresetQuality, @"");
  presets.itemArray.lastObject.toolTip = text(@"1.5배 · 화면 주사율에 맞춤", @"1.5x · Match Display Rate");
  add(presets, text(@"균형", @"Balanced"), mono::PresetBalanced, @"");
  presets.itemArray.lastObject.toolTip = text(@"1.25배 · 초당 240회 저지연", @"1.25x · Pace 240 Low Latency");
  add(presets, text(@"최상 성능", @"Best Performance"), mono::PresetPerformance, @"");
  presets.itemArray.lastObject.toolTip = text(@"1배 · 초당 240회 저지연", @"1x · Pace 240 Low Latency");
  [presets addItem:[NSMenuItem separatorItem]];
  NSMenu* custom = menu(presets, text(@"사용자 설정", @"Custom"));
  add(custom, text(@"기본 배율", @"Default Scale"), mono::ScaleDefault, @"");
  add(custom, text(@"1배", @"1x"), mono::Scale100, @"");
  add(custom, text(@"1.25배", @"1.25x"), mono::Scale125, @"");
  add(custom, text(@"1.5배", @"1.5x"), mono::Scale150, @"");
  add(game, text(@"V8 64 MiB (실험)", @"V8 64 MiB (Experimental)"), mono::LargeHeap, @"");
  add(game, text(@"중간 배율 (DPR 0.85)", @"Medium Scale (DPR 0.85)"), mono::MediumDensity, @"");
  add(game, text(@"저배율 (DPR 0.675)", @"Low Scale (DPR 0.675)"), mono::Density, @"");
  add(game, text(@"자동 화질 (실험)", @"Auto Quality (Experimental)"), mono::AutoQuality, @"");
  game.itemArray.lastObject.toolTip = text(
      @"1.25배에서 시작해 0.85~1.5배 사이로 조절합니다. 프레임 속도 설정은 유지합니다.",
      @"Starts at 1.25x and adjusts between 0.85x and 1.5x without changing Pace.");
  add(game, text(@"자동 배율", @"Auto Scale"), mono::AutoDensity, @"");
  [game addItem:[NSMenuItem separatorItem]];
  NSMenu* pace = menu(game, text(@"프레임 속도 조절", @"Pace (Uncapped)"));
  game.itemArray.lastObject.toolTip = text(@"프레임 제한을 해제한 상태에서 웹페이지의 초당 갱신 횟수를 조절합니다.", @"Adjust page update frequency in any Uncapped mode.");
  add(pace, text(@"화면 주사율에 맞춤 (실험)", @"Match Display Rate (Experimental)"), mono::PaceDisplay, @"");
  add(pace, text(@"자동 조절 (실험)", @"Adaptive Pace (Experimental)"), mono::PaceAdaptive, @"");
  add(pace, text(@"초당 120회 (⇧F7)", @"Pace 120 (⇧F7)"), mono::Pace120, @"");
  add(pace, text(@"초당 240회 (⇧F8)", @"Pace 240 (⇧F8)"), mono::Pace240, @"");
  add(pace, text(@"초당 240회 저지연 (실험)", @"Pace 240 Low Latency (Experimental)"), mono::PaceLowLatency, @"");
  add(pace, text(@"초당 288회 (실험 · ⇧F9)", @"Pace 288 (Experimental · ⇧F9)"), mono::Pace288, @"");
  [game addItem:[NSMenuItem separatorItem]];
  add(game, text(@"이 사이트에 성능 설정 저장", @"Save Performance Settings for This Site"), mono::SaveProfile, @"");
  game.itemArray.lastObject.toolTip = text(@"현재 배율과 프레임 속도 설정을 저장하고 다음 방문부터 자동으로 적용합니다.", @"Save the current scale and Pace for future visits.");
  add(game, text(@"이 사이트의 성능 설정 삭제", @"Delete Performance Settings for This Site"), mono::DeleteProfile, @"");
  [game addItem:[NSMenuItem separatorItem]];
  add(game, text(@"메모리 회수 요청 (일시정지 권장)", @"Request Memory Cleanup (Pause First)"), mono::CollectMemory, @"");
  game.itemArray.lastObject.toolTip = text(@"화면이 잠시 멈출 수 있습니다. 게임을 일시정지한 뒤 사용하세요.", @"Pause the game first. The page may briefly freeze.");
  add(game, text(@"앱 전환 1분 후 메모리 회수", @"Clean Up Memory After 1 Minute in Background"), mono::BackgroundCleanup, @"");
  game.itemArray.lastObject.toolTip = text(@"다른 앱으로 전환하면 1분 뒤 한 번 회수합니다. 그 전에 돌아오거나 페이지가 바뀌면 취소됩니다.",
                                          @"Request cleanup once after switching apps. Returning or navigating before the minute is up cancels it.");
  add(game, text(@"Orbit 벤치마크", @"Orbit Benchmark"), mono::Benchmark, @"");
  NSApp.mainMenu = bar;
