# Chromium 156의 폰트와 이미지 디코딩

Mono macOS의 CEF 156.0.35, Chromium 156.0.8078.149에서 관찰했다.
이번 장면에서 가장 유력한 엔진 최적화 후보는 같은 문서가 반복해서 전달하는 폰트 바이트의 처리다.
이 브랜치는 진단 도구와 관측 결과만 포함한다.

## 싱글 플레이 재시작

Apple M4 Pro에서 한 게임의 동일한 장면을 무음으로 실행했다. Uncapped 1배, DPR 1,
1280 × 717, Pace 해제 상태에서 페이지 함수 교체 없이 일시 정지 후 세 번 재시작했다.
Chromium Tracing에서 blink, blink.user_timing, disabled-by-default-devtools.timeline을 켰다.
재시작 마커와 같은 렌더러 프로세스에서 이후 2.5초 동안 시작한 완료 이벤트를 셌다.
메인 스레드는 마커의 스레드 ID로 구분했다. 각 회차의 두 DecodeFont 이벤트가 모두 세 번째 긴
requestAnimationFrame 콜백 간격 안에 들어왔다.

| 회차 | 세 번째 간격 | 첫 DecodeFont | 두 번째 DecodeFont | 이벤트 합계 |
| --- | ---: | ---: | ---: | ---: |
| 1 | 126.6 ms | 37.56 ms | 36.99 ms | 74.55 ms |
| 2 | 129.9 ms | 38.56 ms | 38.16 ms | 76.72 ms |
| 3 | 123.2 ms | 38.40 ms | 37.35 ms | 75.75 ms |

같은 관측 범위에서 ImageDecoder::DecodeFrameBufferAtIndex와 Decode Image는 모두 0건이었다.
페이지의 자체 픽셀 처리나 다른 프로세스의 작업은 이 이벤트들로 파악할 수 없다.
가장 긴 두 번째 간격은 각각 181.6, 176.0, 173.6ms로 폰트 디코딩보다 먼저 발생했다.
이벤트 시간을 그대로 절감 가능 시간으로 간주할 수 없다.

## 로컬 대조 실험

macOS에서 Mono를 빌드한 뒤 websocket-client를 설치한 Python으로
`python bench/native_decode.py`를 실행한다. 임시 프로필의 빈 페이지에서 로컬 Arial.ttf
773,236바이트와 저장소의 apex.jpg(1672 × 941)를 사용한다. 폰트 파일은 저장소에 포함하지 않는다.
각 방식은 첫 호출을 제외하고 6회 측정했다. 독립적으로 세 번 실행했으며 표의 시간은 각 실행에서
얻은 중앙값의 범위다. 횟수는 세 실행에서 동일했다.

| 입력 | 반복 6회 중 추적 이벤트 | 메인 스레드 이벤트 | 완료까지 중앙값 범위 |
| --- | ---: | ---: | ---: |
| 같은 ArrayBuffer로 새 FontFace | 6 | 6 | 1.00–1.10 ms |
| 같은 Blob에 새 URL로 새 FontFace | 6 | 0 | 1.45–1.50 ms |
| 한 Blob URL로 새 FontFace | 0 | 0 | 0–0.05 ms |
| 같은 JPEG Blob으로 createImageBitmap | 6 | 0 | 3.95–4.05 ms |
| 디코딩해 둔 ImageBitmap으로 createImageBitmap | 0 | 0 | 0–0.05 ms |

폰트는 생성 직전부터 load() 완료까지, 이미지는 호출 직전부터 Promise 완료까지 측정했다.
Blob URL 생성, 원본 ImageBitmap 준비, 캔버스에 그리기와 픽셀 비교는 제외했다.
0ms는 타이머 해상도 이하일 수 있다. 폰트는 DecodeFont, 이미지는 ImageDecoder::DecodeFrameBufferAtIndex를
세었다. 후자는 프레임 조회도 포함하므로 실제 디코딩 횟수와 항상 일치하지는 않는다.
첫 호출에서는 세 폰트 방식과 JPEG Blob 모두 이벤트가 하나씩 발생했다.
각 방식의 글자 샘플과 이미지 전체 픽셀을 각각 같은 종류의 기준과 비교했다.
이후 페이지 준비 확인과 이름 없는 이벤트 처리를 보완하고 추가 실행에서 이벤트 횟수와 픽셀 일치를 재확인했다. 표에는 최초 세 실행만 포함했다.

## 소스 경로와 적용 범위

- [FontFace](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/core/css/font_face.cc#1062)는 배열 입력을
  [BinaryDataFontFaceSource](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/core/css/binary_data_font_face_source.cc#16)에 전달한다.
  [FontCustomPlatformData](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/platform/fonts/font_custom_platform_data.cc#327)가
  [DecodeWebFont](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/platform/fonts/web_font_decoder.cc#275)를 호출한다.
  DecodeFont 이벤트는 검증 처리 구간을 포함하며 이후 타입페이스 생성까지의 전체 시간을 나타내지 않는다.
- URL 로딩 경로의 [FontResource](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/core/loader/resource/font_resource.cc#309)는
  저장한 폰트 데이터가 있으면 반환할 수 있다. 페이지를 제어한다면 같은 문서에서 같은 URL을 유지하고
  사용이 끝나면 해제하는 방법을 시험할 수 있다. 바이트 생성자를 URL 방식으로 자동 치환하면 로딩 시점과
  오류 동작이 달라진다.
- [ImageBitmapFactories](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/modules/canvas/imagebitmap/image_bitmap_factories.cc#420)는
  Blob을 읽은 후 작업 스레드에서 [프레임 조회](https://chromium.googlesource.com/chromium/src/+/refs/tags/156.0.8078.149/third_party/blink/renderer/platform/image-decoders/image_decoder.cc#629)를 수행한다.
  직접 관리하는 페이지에서는 원본 ImageBitmap을 유지하는 비용과 재생성 비용을 비교할 수 있다.
  이 방식은 [페이지 자체 디코더 실험](https://github.com/younghyundev/mono-browser/blob/c5806473f7cbd2ff5d31fdfb136b6529bc484d09/bench/decode-replay.md)과 적용 대상이 다르다.

엔진 실험을 진행한다면 같은 문서 안에서 이미 검증에 성공한 폰트의 불변 결과만 제한적으로 보관하고
입력 전체와 처리 옵션이 일치할 때만 다시 사용하는 방식이 후보이다. 각 FontFace 객체의 참조와 속성은
독립적으로 유지해야 한다. 이 변경을 평가하려면 현재 배포 바이너리 대신 수정한 Blink를 포함하는
CEF 빌드가 필요하다. 이 실험으로 브라우저 전반의 속도 개선이나 메모리 비용은 확인하지 않았다.
