# 레이싱 게임 부스터와 GPU 명령 대기

[회차별 집계](kart-gpu.csv) · [이전 부스터 측정](kart-boost.md)

## 결과

같은 1배 해상도에서 부스터의 긴 프레임을 줄이고 싶으면 **Sync 1x**, 키 이벤트 뒤 다음 갱신까지 대기를 줄이고 싶으면 **Uncapped 1x**를 선택한다. macOS에서 상단 모드 버튼으로 선택한 다음 앱을 완전히 종료하고 다시 연다. 기존 설정은 자동으로 바꾸지 않는다.

| 조건 | 유효 주행 | GPU 명령 최장 대기 중앙값 | 부스터 rAF 최장 간격 중앙값 | 키 이벤트 → rAF 중앙값 |
|---|---:|---:|---:|---:|
| Uncapped 1x | 3 | 34.93ms | 37.7ms | 3.0ms |
| Uncapped 1x + slice | 3 | 27.74ms | 21.1ms | 2.5ms |
| Uncapped 1x + flush | 2 | 32.27ms | 27.1ms | 2.65ms |
| Sync 1x | 3 | 1.05ms | 10.0ms | 6.4ms |

Uncapped 1x 기본 세 주행에서 최장 대기는 모두 GetProgramiv 내부에서 관측됐다. 대기 구간의 약 92~93%가 다른 스레드의 WebGL 작업과 겹쳤다. Sync 1x는 같은 크기의 캔버스에서 최장 대기가 0.87~1.06ms였다. 콜백 빈도는 직선에서 초당 약 790회에서 120회로 낮아졌다. 명령을 적게 제출하면 대기열이 짧아진다는 설명과 부합하지만, 이 기록으로 하드웨어 내부의 병목이나 셰이더 컴파일 여부까지 특정할 수는 없다.

slice와 flush 모두 35ms 이상의 대기가 재발해 앱에는 넣지 않았다. 설정별 표본이 작고 실행 순서가 고정돼 있다. 다른 GPU나 모니터 주사율, 전체 화면에서는 결과가 다를 수 있다.

## 실험 조건

Apple M4 Pro, macOS 26.7.4, Mono Browser / Chromium 156에서 빌리지 고가의 질주 싱글 연습 타임어택을 무음으로 반복했다. 모든 조건에서 게임 영역 1280×717, DPR 1, 첫 캔버스 1264×711을 확인했다. Auto, 고정 저배율, Compact는 끄고 백그라운드 제한을 해제했다. 앱을 다시 열 때마다 예열했다.

[Chromium GPU 기능 정의](https://chromium.googlesource.com/chromium/src/+/master/gpu/config/gpu_finch_features.cc)에 따라 다음 설정을 순서대로 비교했다. 실행 인자로 기능 변경을 요청했다. 번들 내부에서 실제로 사용한 명령 개수를 직접 확인하지 못했다.

- base는 앱 기본 Uncapped 1x다.
- slice는 `--enable-features=IncreasedCmdBufferParseSlice`로 명령 버퍼 간 전환 전 처리 한도를 늘리는 실험이다.
- flush는 `--disable-features=ConditionallySkipGpuChannelFlush`로 조건부 GPU 채널 플러시 생략을 끄는 실험이다. slice와 동시에 적용하지 않았다.
- sync는 기본 Sync에 `--force-device-scale-factor=1`만 더했다. 새 Sync 1x 모드가 이 조합을 저장한다.

표는 각 주행의 최장값에 중앙값을 적용했다. 입력 열은 각 조건에서 모든 키다운을 합쳐 계산했다. 부스터 입력 710ms 후 벽에 충돌해 속도가 0인 flush1, flush4, flush5는 제외했다.

새 빌드의 별도 확인 주행 verify1은 임시 프로필에 sync-1x를 저장하고 배율 관련 시작 옵션 없이 해당 모드를 적용했다. 첫 캔버스는 1264×711, 부스터 구간은 120.03 rAF/s였다. 캡처에서 벽 가까이 감속한 주행이라 저장 설정 확인에만 사용하고 위 비교에서는 제외했다.

## 측정과 해석

가속 5.48초 후 우회전, 5.58초 후 드리프트, 9.7초 후 부스터를 입력했다. 부스터 직후 620ms를 집계하고 710ms 뒤 화면으로 충돌을 확인했다. 입력 시각은 페이지의 합성 키 이벤트 타임스탬프와 Performance.getMetrics의 NavigationStart로 추적 시계에 맞췄다. 추적 범주는 `-*,gpu,blink,devtools.timeline,cc`다. 상세 추적 자체가 부하를 더할 수 있다.

- wait_peak_ms는 추적된 WaitForGetOffset 중 가장 긴 대기다. wait_union_ms는 관측 구간에서 대기한 시간 구간의 합집합 길이다. program_wait_peak_ms는 같은 스레드의 GetProgramiv에 포함된 가장 긴 대기다. 중첩 상위 이벤트의 시간을 더하지 않았다.
- webgl_starts_during_peak는 최장 대기 중 시작된 WebGL 이벤트 수다. webgl_overlap_ms는 최장 대기와 WebGL 이벤트가 겹친 시간으로, 여러 스레드가 겹쳐도 한 번만 센다. 수집 시 WebGL 이벤트는 0.5ms보다 긴 것만 남겼다. GPU 하드웨어 사용률이나 명령 대기열의 정확한 길이를 나타내지 않는다.
- raf_peak_ms는 단일 rAF 최장 간격이다. slow_run_ms는 8.33ms 초과 간격이 연속된 구간 중 가장 긴 시간이다. key_to_raf_ms는 회당 키다운 다섯 건의 중앙값이다. 모니터 표시와 물리 키보드 지연은 측정하지 않았다.

## 로컬 기록 재집계

`python bench/gpu_wait.py bench/runs/gpu-20261221/*.json`으로 집계한다. 각 파일은 부스터 입력 대비 밀리초 단위의 frames 배열, 입력별 [리스너 대기, 다음 rAF 대기] 쌍의 latency 배열, [입력 대비 시작 시각, 지속 시간, 스레드 ID, 이벤트 이름] 형태의 events 배열을 포함한다. 원본 브라우저 프로필과 화면 캡처는 저장소에 포함하지 않는다.
