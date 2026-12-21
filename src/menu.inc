- (void)monoCommand:(NSMenuItem*)item {
  mono::Perform((int)item.tag);
}

- (BOOL)validateMenuItem:(NSMenuItem*)item {
  if (item.action != @selector(monoCommand:)) return YES;
  auto state = mono::Status((int)item.tag);
  item.state = state.checked ? NSControlStateValueOn : NSControlStateValueOff;
  if (!state.title.empty())
    item.title = [NSString stringWithUTF8String:state.title.c_str()];
  return state.enabled;
}

- (void)createApplication:(id)object {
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
  [appMenu addItemWithTitle:@"Mono Browser 가리기" action:@selector(hide:) keyEquivalent:@"h"];
  [appMenu addItem:[NSMenuItem separatorItem]];
  [appMenu addItemWithTitle:@"Mono Browser 종료" action:@selector(terminate:) keyEquivalent:@"q"];

  NSMenu* edit = menu(bar, @"편집");
  [edit addItemWithTitle:@"실행 취소" action:@selector(undo:) keyEquivalent:@"z"];
  [edit addItemWithTitle:@"다시 실행" action:@selector(redo:) keyEquivalent:@"Z"];
  [edit addItem:[NSMenuItem separatorItem]];
  [edit addItemWithTitle:@"오려두기" action:@selector(cut:) keyEquivalent:@"x"];
  [edit addItemWithTitle:@"복사" action:@selector(copy:) keyEquivalent:@"c"];
  [edit addItemWithTitle:@"붙여넣기" action:@selector(paste:) keyEquivalent:@"v"];
  [edit addItemWithTitle:@"모두 선택" action:@selector(selectAll:) keyEquivalent:@"a"];

  NSMenu* go = menu(bar, @"이동");
  add(go, @"주소창 선택", mono::Address, @"l");
  add(go, @"입력한 주소 열기", mono::Open, @"");
  add(go, @"뒤로", mono::Back, @"[");
  add(go, @"새로고침", mono::Reload, @"r");
  [go addItem:[NSMenuItem separatorItem]];
  add(go, @"라이브러리", mono::Library, @"");
  add(go, @"즐겨찾기에 추가", mono::Save, @"d");

  NSMenu* view = menu(bar, @"보기");
  add(view, @"전체 화면 전환 (F11)", mono::Focus, @"");
  add(view, @"작은 창 (864 × 486)", mono::Compact, @"");
  add(view, @"성능 표시 (HUD)", mono::Meter, @"");
  add(view, @"음소거", mono::Audio, @"m");
  view.itemArray.lastObject.keyEquivalentModifierMask =
      NSEventModifierFlagCommand | NSEventModifierFlagShift;

  NSMenu* hero = menu(view, @"시작 화면");
  add(hero, @"흑백 광선", mono::HeroVelocity, @"");
  add(hero, @"붉은 서킷", mono::HeroApex, @"");
  add(hero, @"푸른 크롬", mono::HeroOrbit, @"");

  NSMenu* game = menu(bar, @"게임");
  NSMenu* render = menu(game, @"렌더링 모드 (재시작 후 적용)");
  add(render, @"Sync", mono::ChooseSync, @"");
  add(render, @"Uncapped", mono::ChooseUncapped, @"");
  add(render, @"Uncapped 1x", mono::ChooseUncapped1x, @"");
  add(render, @"Sync 1x", mono::ChooseSync1x, @"");
  add(game, @"V8 64 MiB (실험)", mono::LargeHeap, @"");
  add(game, @"중간 배율 (DPR 0.85)", mono::MediumDensity, @"");
  add(game, @"저배율 (DPR 0.675)", mono::Density, @"");
  add(game, @"자동 배율", mono::AutoDensity, @"");
  [game addItem:[NSMenuItem separatorItem]];
  NSMenu* pace = menu(game, @"Pace (Uncapped)");
  game.itemArray.lastObject.toolTip = @"Uncapped 또는 Uncapped 1x에서 웹페이지의 갱신 빈도를 조절합니다.";
  add(pace, @"Pace 120 (⇧F7)", mono::Pace120, @"");
  add(pace, @"Pace 240 (⇧F8)", mono::Pace240, @"");
  add(pace, @"Pace 288 (실험 · ⇧F9)", mono::Pace288, @"");
  [game addItem:[NSMenuItem separatorItem]];
  add(game, @"이 사이트에 성능 설정 저장", mono::SaveProfile, @"");
  game.itemArray.lastObject.toolTip = @"현재 배율과 Pace를 저장하고 다음 방문부터 자동으로 적용합니다.";
  add(game, @"이 사이트의 성능 설정 삭제", mono::DeleteProfile, @"");
  [game addItem:[NSMenuItem separatorItem]];
  add(game, @"메모리 회수 요청 (일시정지 권장)", mono::CollectMemory, @"");
  game.itemArray.lastObject.toolTip = @"화면이 잠시 멈출 수 있습니다. 게임을 일시정지한 뒤 사용하세요.";
  add(game, @"Orbit 벤치마크", mono::Benchmark, @"");
  NSApp.mainMenu = bar;
