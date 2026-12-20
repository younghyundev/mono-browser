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
