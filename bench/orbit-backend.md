# WebGL on WebGPU 호환성 및 Orbit 비교

2026년 12월 21일 · Apple M4 Pro · macOS 26.7.4 · CEF 156.0.35 · Chromium 156.0.8078.149 · [측정값](orbit-backend.csv)

## 카트웹 적용 여부

기존 WebGL 게임에는 기본 ANGLE Metal 경로를 유지한다. [ANGLE의 실험 가이드](https://chromium.googlesource.com/angle/angle.git/+/HEAD/doc/WebGLOnWebGPU.md)에 따라 임시 프로필에서만 `--enable-features=WebGLOnWebGPU`를 요청했다. 이 기능은 ANGLE을 통해 WebGL 호출을 WebGPU로 변환하는 경로다.

기본 WebGL 2와 WebGPU 직접 호출은 모두 64×64 렌더 타깃의 중앙 픽셀에서 RGBA [64, 128, 255, 255]를 반환했다. 각각 ANGLE Metal Renderer와 apple metal-3로 표시됐다.

변환 옵션을 켜면 Orbit에서 렌더러가 종료됐다. 별도의 루프백 페이지에서도 WebGL 1과 2의 컨텍스트 생성 직전까지 도달한 후 생성 완료 신호가 오지 않았고 macOS에 렌더러 종료 기록이 남았다. WebGL 2의 경우 DevTools에서도 Inspector.targetCrashed를 확인했다. 정확한 원인은 미확정이다. 이 상태로 게임 계정에 접속하거나 일반 앱에 옵션을 추가하지 않았다.

## 직접 호출 벤치마크

아래 값은 Orbit에 별도로 작성한 WebGPU 렌더러와 기존 WebGL 2 렌더러의 작업 시간이다. WebGL 변환 성능이나 카트웹 FPS를 측정한 값으로 사용할 수 없다.

| 장면 | 인스턴스 | WebGL 2 | WebGPU 직접 호출 | 시간 변화 |
|---|---:|---:|---:|---:|
| 1280×720 | 960 | 0.1875ms | 0.1959ms | 4.5% 증가 |
| 1920×1080 | 4,800 | 0.7750ms | 0.5709ms | 26.3% 감소 |

- Sync 1x에서 같은 메시와 장면 크기를 사용했다. 셰이더는 GLSL에서 WGSL로 옮기고 깊이 범위와 화면 Y축 차이를 보정했다.
- API별로 6회씩 새 임시 프로필에서 실행했다. 각 쌍의 실행 순서를 번갈아 바꿨다. 회차마다 12장을 연속 제출한 뒤 한 픽셀을 읽었다. 9묶음 중 예열 2묶음을 제외하고 묶음 시간을 12로 나눈 값의 중앙값을 구했다. 표는 회차별 중앙값 6개의 중앙값이다.
- WebGL은 캔버스에 그린 뒤 readPixels로 읽고 WebGPU는 별도 텍스처에서 버퍼로 복사한 뒤 mapAsync로 읽는다. 제출 및 동기화 비용이 포함되며 화면 표시와 입력은 제외된다. 정밀한 GPU 실행 시간이나 실제 FPS를 추론할 수 없다. 720p의 작은 차이는 회차별 변동 범위 안에 있다.
- 첫 장면에서 RGB 중 한 채널이라도 8비트 값 차이가 3을 넘는 픽셀은 720p에서 4개, 1080p에서 29개였다. 전체 픽셀의 1% 초과 또는 채널 평균 절대 오차 1 초과를 실패로 처리했다. 이 검사는 첫 장면에 한정된다.

## 재현

macOS 빌드 후 websocket-client가 설치된 가상 환경에서 실행한다. 테스트는 로컬 페이지와 무음 임시 프로필만 사용한다.

```sh
python bench/check_backend.py --orbit --repeat 6
```

`python bench/check_backend.py --bridge`는 변환 경로 확인용 별도 진단이다. 이 버전에서는 임시 렌더러 종료와 오류 코드가 예상된다. 픽셀 검사에 성공하더라도 기본 경로로 돌아갔을 수 있으므로 실제 경로가 확인되기 전에는 통과 처리하지 않는다.
