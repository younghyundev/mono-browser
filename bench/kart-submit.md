# 레이싱 게임 Pace 240에서 WebGL 명령 제출 시점 비교

기본 동작을 유지했다. 매 콜백 묶음 뒤 gl.flush()를 추가하면 GPU 명령 최장 대기의 중앙값이 0.128ms 줄었지만, 렌더러의 최장 프레임 제출 간격은 세 쌍 중 두 쌍에서 늘었다. 키 누름부터 다음 콜백까지의 중앙값은 같았다.

| 주행별 통계의 중앙값 | 기본 | gl.flush() 추가 |
|---|---:|---:|
| 직선 콜백/초 | 239.66 | 239.30 |
| 부스터 구간 제출/초 | 241.82 | 240.98 |
| 최장 프레임 제출 간격 | 5.732ms | 6.238ms |
| 최장 GPU 버퍼 교체 시작 간격 | 6.173ms | 6.090ms |
| GPU 명령 최장 대기 | 0.868ms | 0.740ms |
| 키 누름 → 다음 콜백 | 2.6ms | 2.6ms |

[6회 주행 기록](kart-submit.csv) 중 f2에서만 부스터 입력 613.024ms 후 시작된 38.066ms의 제출 간격이 있었다. 같은 시점에 페이지 콜백 간격은 37.9ms, GPU 버퍼 교체 시작 간격은 37.87ms였다. 이 회차에서 기록된 WaitForGetOffset은 입력 후 약 104ms에 집중돼 해당 지연과 겹치지 않았다. 한 번의 관측으로 원인을 특정할 수 없다. 여섯 번 모두 입력 710ms 후 캡처에서 부스터 효과와 239~240km/h 주행을 확인했다.

[후속 8회 주행에서 렌더러 작업과 메모리 회수 시점을 추적했다.](kart-stalls.md)

## 측정 방법

Apple M4 Pro, macOS, Mono Browser `765d78a`, 테스트 게임 v39.11. 음소거한 임시 프로필로 Uncapped 1x에서 Pace 240을 켰다. 빌리지 고가의 질주 싱글 연습 타임어택을 한 번 예열하고 [이전과 같은 조작](kart-pacing.md#측정-방법)으로 b1 → f1 → f2 → b2 → b3 → f3 순서로 반복했다.

- 기본 조건 b는 게임의 WebGL 명령 제출 동작을 유지했다. 실험 조건 f는 이미 연결된 1264×711 WebGL 2 컨텍스트에서 Pace 콜백 묶음이 끝날 때마다 `gl.flush()`를 한 번 더 호출했다. 완료를 기다리는 `gl.finish()`는 사용하지 않았다. flush_calls는 가속 전부터 캡처 직후까지 추가한 호출 수다. [이전 GPU 채널 설정 실험](kart-gpu.md)과 변경 위치가 다르다.
- 가속 8.8초 후부터 Chromium 추적 범주 `-*,gpu,cc,viz,disabled-by-default-devtools.timeline.frame,blink.user_timing`을 기록했다. 부스터 입력 시 페이지의 mono-boost 마크를 기준으로 이후 620ms를 집계했다. 직선 콜백과 키 입력은 [기존 분석](kart-phase.md)과 같은 방식으로 측정했다. 추적 자체가 성능에 영향을 줄 수 있다.
- 제출은 DrawFrame을 기록한 렌더러 스레드에서 `SubmitCompositorFrameToPresentationCompositorFrame` 단계가 시작된 시각이다. 같은 시각이 중복되면 한 번만 센다. GPU 쪽은 단일 GPU 스레드의 `SkiaOutputSurfaceImplOnGpu::SwapBuffers` 시작 시각을 사용했다. 이 값에는 브라우저 UI도 영향을 줄 수 있다. 양쪽의 프레임을 일대일로 대응시키지 않았으며 실제 모니터 표시 지연은 측정하지 않았다.
- 빈도는 구간 안에 완전히 포함된 간격으로 계산했다. 최장 간격은 구간 경계에 걸친 경우에도 전체 길이를 썼다. submit_peak_start_ms는 부스터 입력 기준 최장 제출 간격의 시작 시각이다. GPU 명령 대기는 [WaitForGetOffset 집계](kart-gpu.md)를 사용했다.

[집계 코드](submit.py)는 로컬에서 `python bench/submit.py bench/runs/submit/[bf]*.json`으로 실행한다. [기존 추적 형식](kart-phase.md)에 count(추가 호출 횟수)를 더하고 draw, submit, swap은 각각 프로세스/스레드별로 묶은 시각 배열(ms)을 사용한다.
