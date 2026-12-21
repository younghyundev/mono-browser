# 레이싱 게임 부스터 전후 렌더러 작업 추적

[기존 제출 실험](kart-submit.md)에서 관측한 약 38ms의 멈춤은 이번 8회 주행에서 재현되지 않았다. 당시의 메인 스레드 기록은 남아 있지 않아 원인은 미확정이다. Mono의 기본 동작은 유지했다.

| 부스터 입력 후 620ms 안에서 관측한 최댓값 | 기본 4회 | gl.flush() 추가 4회 |
|---|---:|---:|
| 페이지 콜백 간격 | 6.3ms | 6.5ms |
| 프레임 제출 간격 | 6.252ms | 6.667ms |
| 메인 스레드 단일 작업 | 3.217ms | 3.316ms |
| 단일 JS 호출·실행 구간 | 3.049ms | 3.165ms |
| 단일 메모리 회수 이벤트 | 0.757ms | 0.667ms |

8회 모두 입력 710ms 후 캡처에서 부스터 효과와 240km/h를 확인했다. 회차별 가장 긴 콜백 간격에 메모리 회수 작업이 겹친 경우는 세 번이었다. 겹친 시간은 0.583~0.750ms였다.

## 부스터 전의 별도 관측

[입력 전 800ms 안에 완전히 포함된 8.33ms 초과 간격](kart-stalls-before.csv)을 확인했다. 기본 설정 b4에서 입력 629.9ms 전에 시작된 10.6ms 간격 안에 MajorGC 6.169ms가 포함됐다. 비교에서 제외한 예열 주행에서도 입력 257.2ms 전 11.9ms 간격에 MajorGC 6.429ms가 겹쳤다. 두 구간 모두 WaitForGetOffset은 겹치지 않았다. 메모리 회수가 일부 지연에 기여했을 가능성이 있지만 두 사례는 이전 38ms 멈춤과 시점과 길이가 다르다.

[후속 실험에서 V8 메모리 설정과 주행 전체의 GC 횟수를 비교했다.](kart-v8.md)

## 측정 방법

Apple M4 Pro, macOS, Mono Browser `1783513`, 테스트 게임 v39.11. Uncapped 1x와 Pace 240을 켠 임시 프로필에서 [기존의 제출 시점 실험](kart-submit.md#측정-방법)을 무음으로 반복했다. 예열 후 b1 → f1 → f2 → b2 → b3 → f3 → f4 → b4 순서로 진행했다. b는 기본, f는 Pace 콜백 묶음이 끝날 때 WebGL 2 컨텍스트에 flush를 추가한 조건이다. 회차 기호는 이번 세션에서 새로 매겼다.

- 기존 추적 범주에 devtools.timeline, toplevel, v8, v8.execute, disabled-by-default-v8.gc, renderer.scheduler를 추가했다. 추적 데이터 손실 여부를 확인했다. 상세 추적은 브라우저에 추가 부하를 주므로 이전 실험과 직접적인 성능 비교에는 한계가 있다.
- 부스터 키 입력을 처리하는 시점에 mono-boost 마크를 남겼다. 이 마크와 같은 프로세스 및 스레드인지, 스레드 이름이 CrRendererMain인지 확인한 뒤 완료 이벤트(X)만 집계했다. 페이지 콜백은 performance.now()로 측정해 마크와 약간의 시각 차이가 있을 수 있다.
- [간격별 CSV](kart-stalls.csv)는 부스터 직후 620ms에 걸친 8.33ms 초과 콜백 간격을 모두 기록한다. 초과한 사례가 없으면 가장 긴 간격 하나를 사용한다. 구간 경계에 걸친 간격도 전체 길이를 기록한다. boost_longest 열은 별도로 620ms 안에 포함되는 단일 이벤트 길이의 최댓값이다.
- task_ms는 RunTask, js_ms는 FunctionCall, v8.callFunction, RunMicrotasks 및 EvaluateScript, gc_ms는 V8.GC 계열과 MinorGC 및 MajorGC, wait_ms는 GPU 명령 대기 WaitForGetOffset이 해당 간격에 겹친 시간이다. 각 열 안에서 중첩 구간은 한 번만 센다. 열끼리도 겹칠 수 있어 더하지 않는다. JS 호출 안의 네이티브 작업과 대기 시간이 포함될 수 있다.
- full_task_wall_ms와 full_task_cpu_ms는 간격과 가장 많이 겹치는 RunTask 전체의 경과 시간과 스레드 CPU 시간이다. CPU 시간이 없으면 비워 둔다. 두 값의 차이만으로 운영체제 스케줄링 지연과 동기식 대기를 구분할 수 없다. 실제 모니터 표시 시각도 측정하지 않았다.

## 재집계

로컬 원본은 [기존 제출 추적](kart-submit.md#측정-방법)에 main 배열을 추가한다. 각 항목은 [마크 기준 시작 시각, 지속 시간, 이벤트 이름, 스레드 CPU 시간]이다. 시간은 ms 단위이며 CPU 시간이 누락되면 음수를 쓴다. 아래 명령으로 [간격별 결과](kart-stalls.csv)와 [제출 및 버퍼 교체 기록](kart-stalls-submit.csv)을 각각 생성한다.

```sh
python bench/stalls.py bench/runs/stall/[bf]*.json
python bench/submit.py bench/runs/stall/[bf]*.json
```
