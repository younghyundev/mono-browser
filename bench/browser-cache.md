# HTTP 캐시와 재시작 지연

Apple M4 Pro의 Mono macOS 빌드로 앱 재실행과 게임 내 재시작을 따로 측정했다.
기본 설정에서도 앱을 다시 열면 캐시 가능한 파일을 재사용했다. 이번 측정에서 HTTP 캐시 설정을
바꿔 게임 내 재시작 지연을 줄일 근거는 찾지 못했다.

## 앱 재실행

빌드 후 websocket-client가 있는 환경에서 `python bench/cache_probe.py`를 실행한다.
로컬 서버가 서로 다른 주소로 동일한 1 MiB 데이터를 제공한다. 표는 각 fetch에 대해 서버가 받은 요청 수다.
모든 응답의 길이와 전체 바이트를 검사했다. 각 열의 두 값은 순서대로 첫 요청과 두 번째 요청이다.

| 실행 조건 | 새 프로필 A | A로 재실행 | 새 프로필 B | B에서 캐시 비활성화 요청 후 |
| --- | --- | --- | --- | --- |
| 기본 설정, private 및 max-age=3600 | 1, 0 | 0, 0 | 1, 0 | 1 |
| 임시 폴더를 --cache-path 인자로 추가 | 1, 0 | 0, 0 | 1, 0 | 1 |
| no-store 대조군, 두 설정 모두 | 1, 1 | 1, 1 | 1, 1 | 1 |

각 설정에서 같은 주소를 세 개의 서로 다른 프로세스에서 열었다. 매 실행의 두 번째 fetch 후
세 번째 프로세스에서만 Network.setCacheDisabled(true)를 적용해 한 번 더 요청했다.
설정 간 프로필과 서버는 공유하지 않았다. 이 결과만으로 인자의 내부 처리 여부나
프로필 데이터 전체의 저장 방식을 판단할 수는 없다.
개발 중 한 번은 경로 지정 조건에서 응답 검증에 실패했다. 원인은 확인하지 못했다.
대상 페이지의 주소와 로딩 완료 상태를 확인한 후 측정하도록 수정했고, 이후 두 번의 전체 실행 결과가 표와 일치했다.

## 게임 내 재시작

무음 임시 프로필 하나에서 같은 싱글 플레이 장면에 진입한 뒤 일시 정지 상태에서 여섯 번 재시작했다.
Uncapped 1배, DPR 1, 1280 × 717, Pace 해제 상태였다.
게임 함수나 폰트 생성자는 교체하지 않았다. Network.enable 후 각 회차 직전
Network.setCacheDisabled를 지정하고 약 4초 동안 연속된 requestAnimationFrame 콜백의
최장 간격과 페이지의 PerformanceObserver가 보고한 리소스 건수를 기록했다.

| 회차 | cacheDisabled | 최장 간격 | 리소스 건수 |
| --- | --- | ---: | ---: |
| 1 | false | 189.0 ms | 3 |
| 2 | true | 175.7 ms | 4 |
| 3 | true | 173.2 ms | 1 |
| 4 | false | 173.3 ms | 2 |
| 5 | false | 170.6 ms | 1 |
| 6 | true | 169.5 ms | 2 |

기본 설정과 비활성화 요청의 중앙값은 각각 173.3ms와 173.2ms였다.
두 번째 회차에도 deliveryType이 cache인 항목이 있었다. 리소스 관측에는 이전에 시작해
관측 중 끝난 요청이 포함될 수 있다. 모든 저장 계층이 비워졌다고 가정하지 않았다.
각 조건 세 번의 관측으로 다른 게임이나 첫 로딩의 효과를 추정할 수 없다.

[이전 실험](https://github.com/younghyundev/mono-browser/blob/fb5191f9050e3a4d269d2465361e77d3e953f7cb/bench/combined-restart.md)은
페이지의 디코더가 만든 픽셀과 등록 해제된 폰트 객체까지 재사용했다. HTTP 응답을 다시 써도
페이지가 매번 수행하는 이 작업은 남을 수 있다. 범용 최적화 후보를 좁히려면 브라우저가 직접
디코딩하는 이미지와 페이지에서 직접 처리하는 배열의 비용을 분리해 측정해야 한다.

## 셰이더 상태 조회

이전 [재시작 추적](https://github.com/younghyundev/mono-browser/blob/f1acef9a032418f7382f225e1c3c1a80fed41f10/bench/restart-stalls.md)
3건과 [호출부 추적](https://github.com/younghyundev/mono-browser/blob/df4e5ee31f63ca9158a5d97444d8b130a38a945d/bench/restart-callers.md)
3건도 확인했다. 각 회차에서 가장 긴 콜백 간격 안에 시작하고 종료된 렌더러 메인 스레드의
GLES2Implementation::GetShaderiv와 GetProgramiv 소요 시간 합계는 각각
3.13, 3.03, 3.26, 3.31, 3.06, 2.93ms였다.
조회 호출만 집계했으며 GPU의 셰이더 컴파일 전체 시간은 알 수 없다.
