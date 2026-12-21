# Mono Browser

[한국어](README.ko.md)

Mono Browser is an experimental CEF-based, single-window web game browser for macOS and Windows. Open a game in a dedicated window, save favorites, and monitor frame timing. Performance against Chrome in actual games has not yet been measured.

## Get started

Enter a game URL in the address bar and press Enter. URLs without a scheme use HTTPS. On macOS, the address bar is the only control in the window. Use the menu bar at the top of the screen for the other controls. Windows uses a toolbar.

On macOS, **이동** contains address selection (⌘L), opening the entered address, Back (⌘[), Reload (⌘R), **라이브러리**, and adding or removing favorites (⌘D). **보기** contains fullscreen (F11), compact and restore, the performance HUD, mute (⇧⌘M), and the start screen. **게임** contains rendering modes, V8 settings, scale controls, racing Pace modes, memory collection, and Orbit.

On Windows, use **Library**, **Save**, and **Remove** to manage game URLs on this device. **HUD** shows the top document’s rAF rate, P95 and longest interval, and time from the latest key event to the next callback, updated every second. **Mute** toggles game audio. **Orbit** opens an offline WebGL 2 benchmark. F11 toggles fullscreen and hides the toolbar. Mac keyboard settings may require Fn + F11.

On macOS, choose **보기 → 시작 화면** and select **흑백 광선** (default), **붉은 서킷**, or **푸른 크롬**. The start screen changes immediately, or when you open **이동 → 라이브러리** during a game. The selection persists across restarts and saved favorites appear below the image.

The browser has one window. Login or payment flows requiring a new window may be blocked. Favorites store complete URLs as plain text, so do not save addresses containing login tokens. On macOS they are stored in `~/Library/Application Support/Mono Browser/`. Existing GameBrowser favorites are copied to the new folder on first launch and the originals are preserved.

## Performance and display tips

### Rendering modes

Sync is the default and keeps the browser’s normal synchronization. Uncapped attempts to remove Chromium’s frame limit and can increase power use, heat, and stutter. On macOS choose a mode under **게임 → 렌더링 모드 (재시작 후 적용)**. On Windows click **Sync** or **Uncapped** to select the next mode. Quit the app completely and reopen it to apply the choice. The previous setting remains active while a restart is pending. Select the current mode again to cancel a pending change. The setting applies to all games.

The Mac-only **Sync 1x** keeps synchronization at a display scale of 1 and can help reduce stutter during boosts in the racing game we tested. It may increase the wait from input to the next update. **Uncapped 1x** removes the frame limit and fixes Chromium’s display scale at 1, potentially reducing pixel work on Retina displays. Text and images may look blurry, and actual resolution depends on window size and game settings. See the [Retina scaling test in a racing game](bench/kart-scale.md).

Pace currently supports one racing game site. On Mac, restart in Uncapped 1x, open the game, and click its play area. Check **게임 → 레이싱 게임 (Uncapped 1x)**. If the Pace options are enabled, you can select one there or use the shortcuts below. Selecting the same mode or pressing its shortcut again turns it off. Another shortcut switches modes immediately. Reloading resets it. The numbers are target animation callbacks per second. Pressing or releasing a key advances the next callback in all three modes.

| Shortcut | Mode | When to try it |
| --- | --- | --- |
| Shift+F7 | Pace 120 | Reduce GPU work |
| Shift+F8 | Pace 240 | Seek shorter frame intervals during boosts |
| Shift+F9 | Pace 288 (experimental) | Seek shorter [callback intervals during drifting](bench/kart-288.md) |

In a small [Chromium presentation feedback study](bench/kart-presentation.md) on an Apple M4 Pro at 1264 × 711, Pace 240 had a maximum feedback interval of 8.334 ms in all three runs. Pace 288 had a shorter median interval from the last submission in each group to feedback. Three runs per mode, trace overhead, and the later measurement of Pace 120 limit the conclusion. Feedback does not identify the frame actually displayed or measure input-to-photon latency, and the app default remains unchanged.

Further measurements cover [compositing and GPU load](bench/kart-load.md), [input delay and pacing](bench/kart-pacing.md), [macOS single runs](bench/kart-signed.md), [12 repeated runs and memory](bench/kart-endurance.md), and [Pace callback-list reuse](bench/kart-batch.md). [Drift, boost, and input](bench/kart-input.md) and [additional GPU wait measurements](bench/kart-boost.md) found Sync more stable during boosts. The [GPU command wait comparison](bench/kart-gpu.md) counts waits and consecutive delays after boosts at the same resolution. If local timing records exist, reaggregate them with `python bench/gpu_wait.py bench/runs/gpu-20261221/*.json`.

### Scale and window size

Choose **게임 → 자동 배율** on macOS or **Auto** on Windows to keep the window size and start the page at 1x. Repeated slow frames lower the scale to 0.85x and then 0.675x. After intervals stabilize, quality is restored in steps after waiting at least about five seconds per step. Text can become blurry as soon as Auto is enabled on Retina and other displays with a native scale above 1.

Click **A 1x**, **A .85**, or **A .675** to turn automatic adjustment off and return to the current rendering mode’s default scale. Auto stays active in the current window and starts its assessment at 1x on each new page. Use `--auto-dpr` to start with Auto enabled. Auto takes precedence when combined with `--low-dpr`.

Auto uses the top document’s canvas and browser update intervals. Its effect is limited when a canvas exists only inside a frame or a game fixes its own resolution. Switching scales can briefly interrupt the image. One or two late frames intentionally do not trigger a scale change. See [boost and transition tests](bench/kart-auto.md).

On macOS, **게임 → 중간 배율 (DPR 0.85)** fixes the pixel scale at 0.85 while keeping the window size. It reduces GPU work from the default 1x while retaining more detail than the low setting. It turns off Auto and low scale. Select it again to restore the default. It resets on restart. See [GPU wait and memory at different scales with Pace 288](bench/kart-steady.md).

Choose **게임 → 저배율 (DPR 0.675)** on macOS or **DPR** on Windows to fix the page’s device pixel ratio at 0.675. Select it again to restore the previous scale. It stays active across pages in the same window, resets when the app reopens, and can be enabled at launch with `--low-dpr`. Auto and DPR cannot be active together. This helps games that resize their canvas with the scale, though text and images may blur and games with fixed internal resolutions may not change. The [single-player practice test](bench/kart-dpr.md) used macOS Uncapped 1x with Compact off.

In a normal window choose **보기 → 작은 창 (864 × 486)** on macOS or **Compact** on Windows to set the game area to 864 × 486 without restarting. Use **창 크기 복원** or **Restore** to restore the previous size and position. First exit maximized or fullscreen mode. The size lasts for the current session. Use `--compact` to start small. These dimensions are logical units before display scaling. On Retina, choose Uncapped 1x and restart for the conditions in the [racing game practice run](bench/kart-compact.md). Text and game controls may become small.

### HUD and experimental controls

The HUD’s **Key→rAF** is the time from the latest key input event to the next update callback. **DOM** measures from the event timestamp to the page’s HUD listener and **Wait** measures from that listener to the next callback. Values are milliseconds and independent rounding can make their sum differ by 0.1 ms. Physical keyboard and monitor latency are excluded. Input values are not saved and events from text fields are excluded. Long frames over 33.33 ms are shown in orange. See the [Sync 1x input latency experiment](bench/key-latency.md).

On macOS, pause the game before choosing **게임 → 메모리 회수 요청 (일시정지 권장)**. It requests one garbage collection from the current page and does not pause the game. In a [single practice measurement](bench/kart-resident.md), update callbacks stopped for about 106 ms and memory savings diminished over time. Avoid it while driving.

The Mac-only **게임 → V8 64 MiB (실험)** can be tried once. The [V8 experiment](bench/kart-v8.md) observed fewer collections during a run and higher renderer memory use. Quit with ⌘Q and reopen to apply changes. The setting remains enabled until explicitly turned off.

## Orbit benchmark

Open Orbit, press the benchmark start button, and leave its window unobscured for about 30 seconds. Each stage has a three-second warmup followed by 12 seconds of measurement. Orbit plays no audio and fetches no external assets.

| Stage | Render resolution | Instances | Triangles submitted per frame |
| --- | --- | --- | --- |
| 1 | 1280 × 720 | 960 | 215,040 |
| 2 | 1920 × 1080 | 4,800 | 1,075,200 |

Rotating asteroids are submitted in one instanced draw call with depth testing, back-face culling, and lighting shaders. Actual pixel work depends on occluded faces and objects outside the camera.

Average rAF/s converts the arithmetic mean interval to a rate. 1% Low converts the mean of the slowest 1% of intervals to a rate. P95 and P99 are the 95th and 99th percentile frame intervals, where shorter is more stable. The displayed long-interval count includes intervals more than 0.05 ms over a 30 Hz interval. Reports show a ratio.

HUD and Orbit measure requestAnimationFrame intervals. They do not directly measure a game engine’s internal FPS, GPU completion, actual display output, or input latency. See the [Apple M4 Pro results](bench/2026-12-21.md) and [single-player racing benchmark](bench/racing-2026-12-21.md). Results depend on the tested hardware, workload, and settings.

## Build and developer benchmarks

Use Python 3.12 or newer and CMake 3.31. Apple Silicon Macs need Xcode and Ninja. Windows x64 needs the Visual Studio C++ desktop development tools.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install 'cmake>=3.31,<4' ninja
python build.py
```

In Windows PowerShell, start with `py -3 -m venv .venv` and `.venv\Scripts\Activate.ps1`. The build script verifies the official CEF distribution checksum and reuses the cefsimple platform entry points and sandbox configuration from the SDK. Put changed files in `src`. The macOS app is at `build-mac/tests/cefsimple/Release/Mono Browser.app`. The Windows executable is `MonoBrowser.exe`.

### Local macOS signing

If `~/Library/Application Support/Mono Browser/Signing/identity.sha1` contains the 40-character fingerprint of a local code-signing certificate, `python build.py` signs libraries, CEF, helper apps, and the main app in that order after the build. Keep the private key in the Mac keychain. Without the file, the existing development build method remains in use. If the file exists but the certificate or private key is unavailable, signing fails and the build stops.

The code-signing requirement is pinned to the certificate and app identifier. Moving from ad hoc signing may cause macOS to request Chromium Safe Storage access again. A replacement certificate is treated as a different signature. This is for local development. Distribution requires a separate Developer ID and notarization. Only Mono benchmarks using temporary profiles use a test keychain.

### WebGPU compatibility

The [direct WebGPU rendering experiment in Orbit](bench/orbit-backend.md) is a local development test. Enabling WebGL-on-WebGPU translation in this build terminates the renderer, so the default WebGL path remains in use. On macOS, `python bench/check_backend.py --orbit --repeat 6` compares 3D output and work time for the two APIs without the translation option.

### Compare with Chrome on macOS

After building, install Google Chrome in Applications and run the following.

```sh
python bench/test_report.py
python bench/run.py
python bench/report.py "$(ls -dt bench/runs/[0-9]* | head -1)"
```

The order is Mono, Chrome, Chrome, Mono, Mono, Chrome. Each run uses a separate temporary profile and both apps receive the same mute and background-throttling-disable options. Both load the same Orbit HTML from a temporary loopback server, and statistics are calculated after measurement ends. Raw measurement files stay under `bench/runs` and are excluded from Git. The comparison table shows the median of three results for each metric and app.

### Fixed-viewport pixel check

```sh
python -m pip install websocket-client
python bench/check_render.py
```

The check sets the same 960 × 640 viewport and DPR 1, then reads WebGL pixels to verify that bright pixels were actually drawn. At each resolution it draws 12 frames and synchronously reads one pixel, repeating nine times and discarding the first two. The result includes GPU wait and pixel-read costs. Interpret it separately from displayed frame intervals.
