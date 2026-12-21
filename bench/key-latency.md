# Sync 1x 입력 지연 분석

[레이싱 게임 회차별 CSV](kart-key.csv) · [Orbit 설정별 CSV](orbit-key.csv)

## 레이싱 게임 싱글 연습

Apple M4 Pro, macOS 26.7.4, Chromium 156, Sync 1x에서 빌리지 고가의 질주 연습 타임어택을 무음으로 측정했다. 게임 영역은 1280×717, 첫 캔버스는 1264×711이었다. Auto와 고정 저배율을 끄고 가려진 창의 백그라운드 제한을 해제했다.

| 설정 | 이벤트 | DOM 중앙값 | Wait 중앙값 | 이벤트 → 다음 rAF 중앙값 |
|---|---|---:|---:|---:|
| 기본 | 누름 | 0.6ms | 5.2ms | 6.2ms |
| 두 옵션 | 누름 | 1.2ms | 7.9ms | 9.4ms |
| 기본 | 뗌 | 0.7ms | 5.3ms | 5.8ms |
| 두 옵션 | 뗌 | 0.6ms | 5.3ms | 6.1ms |

기본 설정의 부스터 구간 최장 갱신 간격은 9.6~10.3ms, 두 옵션을 함께 요청했을 때는 9.8~10.0ms였다. 입력 대기 개선은 확인하지 못했다. 120Hz에서 한 주기는 약 8.33ms이고 입력 시점이 한 주기에 균일하게 분포한다면 바로 다음 주기까지 평균 약 4.17ms를 기다린다. 실제 콜백 실행 시각은 렌더링 비용과 스케줄링에 따라 달라진다.

각 조건을 예열한 뒤 가속 5.48초에 우회전, 5.58초에 드리프트, 9.7초에 부스터를 사용했다. 부스터 입력 후 620ms를 집계하고 710ms 후 화면을 확인했다. 벽에 충돌한 both1과 both2는 제외했다. 기본 조건을 먼저 실행해 순서 효과가 있을 수 있다. 표는 조건별로 유효 주행 3회에서 누름 15건, 뗌 15건을 각각 모아 집계했다. CSV는 회당 각 5건의 통계로 P95는 표본 최댓값이다.

## 측정 지표

DOM은 합성 키 이벤트 타임스탬프부터 페이지 리스너 실행까지, Wait는 그 뒤 다음 requestAnimationFrame 콜백 실행까지의 시간이다. 각 표본에서 두 시간을 합쳐 전체 대기를 구한다. 열별 중앙값의 합은 전체 중앙값과 다를 수 있다. 실제 기기 입력, 게임 엔진 반영 및 화면에 표시될 때까지 걸린 시간은 측정하지 않았다. HUD에는 최근 키 누름 한 건만 약 3초간 표시한다.

## 로컬 대조 실험

Orbit에서 WebGL 1280×720 장면을 계속 그리며 1초 예열 후 20~45ms 간격으로 합성 방향키를 120회 보냈다. 설정별로 새 임시 프로필을 사용하고 실행 순서를 역순으로 한 번 더 반복했다. 같은 난수 시드를 사용했다. 테스트용 실행에서만 Chromium 기능 변경을 요청했다. 특정 키 이벤트에 실제 최적화가 적용됐는지는 확인하지 않았다.

- sync는 기본 Sync 1x다.
- urgent는 [UrgentMainFrameForInput](https://chromium.googlesource.com/chromium/src/+/master/third_party/blink/common/features.cc)을 요청했다.
- defer는 [DeferRendererTasksAfterInput](https://chromium.googlesource.com/chromium/src/+/master/third_party/blink/renderer/platform/scheduler/main_thread/main_thread_scheduler_impl.cc)을 요청했다.
- both는 두 기능을 함께 요청했다.

최종 빌드에서 누름 960건을 측정했다. 두 회차의 전체 대기 중앙값은 sync 6.5 / 6.2ms, urgent 6.2 / 6.65ms, defer 6.2 / 7.0ms, both 6.8 / 7.05ms였다. 반복해서 기본 설정보다 빨랐던 조합은 없었다.

가상 환경에 websocket-client를 설치하고 빌드한 뒤 `python bench/input_latency.py`로 Orbit 실험을 실행한다. 로컬 레이싱 게임 기록은 `python bench/input_latency.py --kart bench/runs/key-20261221/*.json`으로 집계한다.
