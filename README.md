# Mono Browser

macOS와 Windows용 단일 창 웹게임 브라우저. 게임 하나를 넓게 보여주고 주소창, 즐겨찾기, 프레임 측정에 집중합니다.

CEF 기반 실험 프로젝트입니다. 실제 게임에서 Chrome 대비 성능은 아직 측정하지 않았습니다.

## 개발 빌드

Python 3.12 이상과 CMake 3.31을 사용합니다. Apple Silicon Mac은 Xcode 및 Ninja, Windows x64는 Visual Studio C++ 데스크톱 개발 도구가 필요합니다.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install 'cmake>=3.31,<4' ninja
python build.py
```

Windows PowerShell에서는 `py -3 -m venv .venv`, `.venv\Scripts\Activate.ps1`로 시작하세요.
빌드 스크립트는 CEF 공식 배포본의 체크섬을 확인하고 SDK 안의 cefsimple 플랫폼 진입점과 샌드박스 설정을 재사용합니다. 수정할 파일은 src 폴더에 둡니다.

macOS 실행 경로는 `build-mac/tests/cefsimple/Release/Mono Browser.app`입니다. Windows 실행 파일은 `MonoBrowser.exe`입니다. 기존 GameBrowser 즐겨찾기는 처음 실행할 때 새 폴더로 복사하며 원본을 보존합니다.

[Apple M4 Pro 측정 결과](bench/2026-12-21.md)

## 첫 실행

주소창에 HTTPS 게임 주소를 입력하고 Enter 또는 Play를 누릅니다. 주소에 스킴을 생략하면 HTTPS를 사용합니다.

| 조작 | 동작 |
| --- | --- |
| Library · Save · Remove | 게임 주소를 이 기기에 저장하거나 목록에서 삭제 |
| HUD | 1초마다 상단 문서의 rAF 빈도, P95와 최장 간격, 최근 키 입력부터 다음 콜백까지의 시간 표시 |
| Sync · Uncapped · Uncapped 1x (Mac) | 클릭해 다음 실행 모드를 선택하고 앱을 완전히 종료한 뒤 다시 열기 |
| DPR · 0.675x | 창 크기를 유지하고 페이지의 픽셀 배율을 낮추거나 복원 |
| Compact · Restore | 일반 창에서 게임 영역을 864×486으로 맞추거나 이전 창 크기와 위치로 복원 |
| Mute | 현재 게임의 오디오 음소거 전환 |
| F11 | 도구 모음을 숨기고 전체 화면으로 전환하거나 복귀. Mac의 키 설정에 따라 Fn + F11 필요 |
| Orbit | 인터넷 없이 실행할 수 있는 WebGL 2 벤치마크 열기 |

이 버전은 단일 창입니다. 새 창을 사용하는 로그인이나 결제는 차단될 수 있습니다. 즐겨찾기는 전체 URL을 일반 텍스트로 저장하므로 로그인 토큰이 포함된 주소는 저장하지 마세요. macOS에서는 `~/Library/Application Support/Mono Browser/`에 저장됩니다.

## 렌더링 모드

기본 Sync는 브라우저 기본 동기화를 유지합니다. Uncapped는 Chromium 프레임 제한 해제를 시도합니다. 전력 소모, 발열, 화면 끊김이 늘 수 있습니다. 상단 버튼에 재시작 표시가 있는 동안에는 이전 설정으로 동작합니다. 현재 모드가 다시 표시될 때까지 버튼을 누르면 변경을 취소합니다. 이 설정은 모든 게임에 공통으로 적용됩니다.

macOS에서는 모드 버튼이 Sync → Uncapped → Uncapped 1x 순으로 바뀝니다. **Uncapped 1x**는 프레임 제한을 해제하고 Chromium 화면 배율을 1배로 고정합니다. Retina에서 게임이 처리할 픽셀 수를 줄일 수 있지만 글자와 화면이 흐려질 수 있습니다. 실제 해상도는 창 크기와 게임 설정에 따라 달라집니다. [카트웹 Retina 배율 비교](bench/kart-scale.md)를 참고하세요.

[카트웹 드리프트·부스터·입력 비교](bench/kart-input.md)와 [GPU 대기 시간 추가 측정](bench/kart-boost.md)에서 Sync가 부스터 구간에서 더 안정적이었습니다. HUD의 Key→rAF는 키 입력 이벤트부터 다음 갱신 콜백까지의 시간입니다. 입력값은 저장하지 않으며 텍스트 입력 필드의 이벤트는 제외합니다. HUD는 33.33ms를 넘는 긴 프레임이 있으면 해당 구간을 주황색으로 표시합니다.

## 창 크기를 유지하면서 해상도 낮추기

게임을 열고 상단 **DPR**을 누르면 페이지에 전달하는 기기 픽셀 배율을 0.675로 고정합니다. **0.675x**를 다시 누르면 기존 배율로 돌아갑니다. 앱을 다시 열면 해제되며 처음부터 적용하려면 실행 옵션 `--low-dpr`을 사용하세요. 다른 페이지로 이동해도 같은 창에서는 적용이 유지됩니다.

배율에 따라 캔버스 크기를 바꾸는 게임에서 효과가 있습니다. 글씨와 게임 화면이 흐려질 수 있고, 자체 해상도를 쓰는 게임은 변화가 없을 수 있습니다. [카트웹 싱글 연습 측정](bench/kart-dpr.md)은 macOS의 Uncapped 1x에서 Compact를 끄고 진행했습니다.

## 작은 창에서 플레이하기

일반 창에서 **Compact**를 누르면 재시작 없이 게임 영역을 864×486으로 조정합니다. 같은 버튼의 **Restore**로 돌아갈 수 있습니다. 최대화나 전체 화면은 먼저 해제하세요. 창 크기 변경은 현재 실행에만 적용되며 처음부터 작은 창으로 열려면 실행 옵션 `--compact`를 사용하세요.

크기는 화면 배율을 적용하기 전의 논리 단위입니다. macOS의 Retina 화면에서 [카트웹 연습 주행](bench/kart-compact.md)과 같은 조건을 원하면 먼저 Uncapped 1x를 선택하고 앱을 다시 여세요. 작은 창에서는 글자나 게임 조작부가 작아질 수 있습니다.

## 3D 부하 측정

Orbit에서 벤치마크 시작을 누른 뒤 창을 가리지 않고 약 30초 동안 유지합니다. 단계별 3초 워밍업 이후 12초씩 측정합니다. 소리를 재생하거나 외부 에셋을 가져오지 않습니다.

| 단계 | 렌더 해상도 | 인스턴스 | 프레임당 제출 삼각형 |
| --- | ---: | ---: | ---: |
| 1 | 1280 × 720 | 960 | 215,040 |
| 2 | 1920 × 1080 | 4,800 | 1,075,200 |

회전하는 소행성을 깊이 테스트, 뒷면 제거, 조명 셰이더와 함께 한 번의 인스턴스 드로 호출로 제출합니다. 실제 픽셀 처리량은 가려진 면과 카메라 밖의 물체에 따라 달라집니다.

- 평균 rAF/s는 측정 간격의 산술 평균을 초당 빈도로 환산합니다.
- 1% Low는 가장 느린 1% 간격의 평균을 초당 빈도로 환산합니다.
- P95와 P99는 프레임 간격의 95, 99백분위수입니다. 짧을수록 안정적입니다.
- 화면에 표시되는 긴 간격 수는 30Hz 간격을 0.05ms 넘게 초과한 횟수입니다. 보고서에서는 비율로 표시합니다.

HUD와 Orbit은 requestAnimationFrame 간격을 측정합니다. 게임 엔진의 내부 FPS, GPU 완료 시간, 실제 디스플레이 출력이나 입력 지연을 직접 측정하지 않습니다.

### macOS에서 Chrome과 비교

빌드 후 Google Chrome이 Applications 폴더에 있으면 실행할 수 있습니다.

```sh
python bench/test_report.py
python bench/run.py
python bench/report.py "$(ls -dt bench/runs/[0-9]* | head -1)"
```

실행 순서는 Mono, Chrome, Chrome, Mono, Mono, Chrome입니다. 매번 별도 임시 프로필을 사용하며 두 앱에 동일한 음소거 및 백그라운드 제한 해제 옵션을 부여합니다. Mono는 내장 HTML을 열고 Chrome은 동일한 파일을 임시 루프백 서버에서 읽습니다. 원시 측정 파일은 bench/runs 아래에만 보관하며 Git에서 제외합니다. 비교표는 각각 세 번의 결과에서 지표별 중앙값을 보여줍니다.

### 고정 뷰포트 픽셀 검사

```sh
python -m pip install websocket-client
python bench/check_render.py
```

동일한 960 × 640 표시 영역과 DPR 1을 설정한 뒤, 실제로 밝은 픽셀이 그려졌는지 WebGL에서 읽어 확인합니다. 해상도별 12프레임을 그린 뒤 픽셀 한 개를 동기식으로 읽는 과정을 9번 반복하고 처음 두 번은 버립니다. 이 수치에는 GPU 작업 대기와 픽셀 읽기 비용이 포함됩니다. 화면에 출력된 프레임 간격과 구분해서 해석하세요.

[카트웹 싱글 타임어택 벤치마크](bench/kartweb-2026-12-21.md)
