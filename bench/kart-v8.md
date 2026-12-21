# 레이싱 게임 Pace 240에서 V8 메모리 설정 비교

이번 측정에서 64MiB 설정은 작은 GC 횟수를 약 49% 줄였다. 주행 직후 렌더러 RSS 중앙값은 약 86MiB 늘었다. 64MiB 설정의 본 측정 구간에서는 8.33ms를 넘긴 콜백 간격이 없었다. 다만 예열 주행에서는 18ms 간격이 발생했다. 대규모 GC가 측정 구간 밖으로 이동했을 가능성이 있어 기본 설정은 유지한다.

| 지표 | 기본 | 64MiB |
|---|---:|---:|
| MinorGC 합계 | 227회 | 115회 |
| MajorGC 합계 | 3회 | 0회 |
| 주행 중 GC 시간 | 44.65ms | 26.32ms |
| 가장 긴 MinorGC | 0.92ms | 1.06ms |
| 8.33ms 초과 간격 합계 | 4회 | 0회 |
| 16.67ms 초과 간격 합계 | 0회 | 0회 |
| 주행 최장 콜백 간격 | 8.35ms | 5.90ms |
| 부스터 최장 콜백 간격 | 5.45ms | 5.45ms |
| 주행 콜백/초 | 240.06 | 240.34 |
| 주행 직후 렌더러 RSS | 2,487MiB | 2,573MiB |

합계를 제외한 값은 조건별 네 주행 통계의 중앙값이다. 각 주행의 분석 구간은 10.32초다. 여덟 번 모두 부스터 입력 710ms 뒤 캡처에서 부스터 효과와 240km/h 주행을 확인했다. [이전의 약 38ms 지연](kart-stalls.md)은 양쪽 모두 재현되지 않았다.

## macOS에서 한 번만 사용하기

데스크톱에 Mono Browser.app이 설치돼 있으면 앱을 완전히 종료하고 [Mono V8 64.command](Mono%20V8%2064.command)를 Finder에서 실행한다. 이 실행은 무음이다. 같은 프로필과 기존 렌더링 모드를 사용한다. 실험처럼 Pace 240을 사용하려면 Uncapped 1x로 시작하고 테스트 게임에서 Shift+F8을 누른다. 실행 옵션은 앱 전체에 적용된다. 종료 후 평소처럼 앱을 열면 기본 V8 설정으로 돌아간다.

## 측정 조건

Apple M4 Pro, macOS, Mono Browser `f9f60e7`, 테스트 게임 v39.11. 빌리지 고가의 질주 개인 연습 타임어택에서 [같은 조작 순서](kart-pacing.md#측정-방법)를 사용했다. 두 조건 모두 Uncapped 1x, Pace 240, 음소거, 임시 프로필, `--enable-precise-memory-info`로 실행했다. 각 조건을 한 번 예열하고 네 번씩 재시작했다.

- base는 기본 V8 설정이다. large는 새 프로세스에 `--js-flags=--max-semi-space-size=64`를 추가했다. 새 객체를 주로 담는 V8 영역의 반공간(semi-space) 크기 상한을 조정하는 실험이다. 로컬 Orbit에서 16, 32, 64를 지정했을 때 보고된 JS 힙 한도는 각각 4,144, 4,192, 4,288MiB였다. 기본값과 32의 힙 한도가 같았다. 게임 페이지에서도 매회 performance.memory.jsHeapSizeLimit을 확인했다. 한도만으로 실제 할당 크기를 알 수 없다.
- 앱을 다시 실행해야 하므로 기본 설정 네 번을 먼저 측정했다. 두 조건의 세션, 캐시, 실행 순서에 따른 차이가 남아 있을 수 있다. 두 세션 모두 수동 GC 요청은 하지 않았다.
- Chromium 추적 범주는 `-*,devtools.timeline,disabled-by-default-v8.gc,blink.user_timing`이다. 부스터 입력 리스너에서 찍은 mono-boost 마크를 기준으로 −9,700ms부터 +620ms까지 집계했다. 메인 스레드의 MinorGC와 MajorGC 완료 이벤트 중 해당 구간과 겹치는 부분만 사용했다. gc_ms는 겹치는 시간대를 중복 없이 합한 값이다. 다른 스레드의 동시 작업, 증분 마킹 등 V8의 모든 메모리 관리 비용을 나타내지는 않는다.
- slow_with_major는 8.33ms를 초과한 페이지 콜백 간격 중 MajorGC와 조금이라도 겹친 횟수다. 한 간격에 이벤트가 여러 번 있어도 한 번만 센다. 시간상 겹침만으로 해당 이벤트가 지연의 유일한 원인이라고 결론 내릴 수 없다. 콜백 빈도는 모니터 표시 FPS와 다르다.
- renderer_mib는 캡처 직후 macOS ps에서 측정한 해당 앱의 렌더러 프로세스 RSS 합계다. 공유 메모리가 중복될 수 있다. js_used_mib는 같은 시점의 Runtime.getHeapUsage usedSize다. 두 지표는 합산하지 않는다.

## 재집계

[집계 도구](v8_gc.py)는 기존 [주행 입력](pacing.py)에 gc, limit, pre, post를 추가로 사용한다. gc는 [부스터 기준 시작 시각(ms), 지속 시간(ms), 이벤트 이름]의 배열이다. limit은 JS 힙 상한(바이트)이다. pre와 post는 각각 주행 전후의 renderer(KiB), processes(렌더러 수), heap(바이트)을 담는다.

원본을 보관한 환경에서 다음 명령으로 [회차별 결과](kart-v8.csv)와 [긴 간격 상세](kart-v8-gaps.csv)를 재생성할 수 있다. drive_time_s는 주행 구간 시작을 기준으로 한 간격의 시작 시각이다.

```sh
python bench/v8_gc.py bench/runs/v8/{base,large}[1-4].json
python bench/v8_gc.py --gaps bench/runs/v8/{base,large}[1-4].json
```
