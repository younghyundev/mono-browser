![Mono Browser — white M with monochrome light trails](assets/velocity.jpg)

# Mono Browser

[한국어](README.ko.md)

Mono Browser is a single-window browser for web games on macOS and Windows. Save your favorite games, play in full screen, and check how smoothly the page updates. This experimental project uses Chromium Embedded Framework (CEF).

[Download the latest release](https://github.com/younghyundev/mono-browser/releases/latest) for Apple Silicon Macs or Windows x64. Extract the entire ZIP. The macOS build is ad hoc signed and unnotarized. The Windows build is unsigned. Each release includes SHA-256 checksums.

[Pace 240 LL measurements](bench/pace-040.md) on muted Orbit showed a **1% Low of 219.9 vs. 170.9 callbacks/s** in Uncapped 1x. With Full Pipeline, key-to-callback P95 fell from **0.90 to 0.45 ms** and mouse P95 from **0.75 to 0.60 ms**. These are medians across four runs per condition against v0.3.1, excluding display latency.

**Pace options** — Sync remains the default. After restarting in Uncapped mode, you can [choose a Pace setting](#pace-experimental) for each site. Try **240 Low Latency** for quicker callbacks after input, **Adaptive** for changing workloads, or **Match Display Rate** to limit callbacks on slower displays.

[CPU use by compositor thread](bench/compositor-cpu.md) compares three pacing targets in a single-player session.

## Mono vs. Chrome

### Single-player game

We ran the same 10.12-second section of one 3D web game three times per setting on an Apple M4 Pro. Chrome used its default sync settings. Both Mono modes used Pace 240. Mono ran about 240 compositor draws per second, compared with 120 for Chrome. Chrome used less CPU. **Uncapped 1x + Pace 240** is a good starting point for this game. Its draw rate was close to that of Full Pipeline and it used about 28% less CPU. Its longest gap was 3.7 ms longer.

| Mode | Draws/s | Draw 1% Low | Key press ms | Longest draw gap ms | Gaps >16.67 ms | CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chrome 159 | 120.0 | 97.6 | 6.5 | 10.4 | 0 | 73.9% |
| Mono Uncapped 1x | 240.4 | 174.7 | 2.0 | 19.7 | 1 | 236.3% |
| Mono Full Pipeline | 240.5 | 171.4 | 1.8 | 16.0 | 0 | 326.3% |

Draws are Chromium DrawFrame events. The monitor may show fewer frames. Key press time runs from a synthetic event to the next page callback. Rates, key times and CPU are medians across runs. The longest gap and total gap count cover all three runs. CPU includes tracing overhead, with 100% representing one core. [Test setup](bench/game-compare.md) · [All nine runs](bench/game-compare.csv)

**Balanced frame pacing.** At a fixed 1.25x scale with Pace 240 Low Latency, five single-player runs had a median 1% low of **189.97 callbacks/s**, ranging from 150.9 to 192.0. Three scheduling variants across eight additional runs showed no consistent gain, so Mono retains the existing scheduler. In separate traces, garbage collection overlapped 8.43 ms of the longest 12.6 ms gap. [Methods and per-run results](bench/steady-240.md)

In [eight more single-player runs](bench/input-wake.md), accepting nearby callbacks for 100 ms after input reduced the median 1% low from 176.5 to 169.7 callbacks/s. Median key-to-callback time rose from 1.75 to 2.00 ms. We kept the existing scheduler.

### Input and presentation feedback

In eight single-player runs, Pace 240 LL and Adaptive Pace reached medians of 243 and 288 callbacks/s. Both recorded 120 Chromium presentation feedback groups/s. Median time from a synthetic key press to matched feedback was 15.05 ms (8 of 12 presses) and 17.72 ms (12 of 12). Uneven coverage limits the comparison. Physical display latency was not measured. [Methods and results (Korean)](bench/input-feedback.md)

### Orbit WebGL 2 benchmark

On an Apple M4 Pro running the Orbit WebGL 2 scene, Chrome and Mono’s default Sync mode both recorded about 120 callbacks per second. **Pace 240 had the shortest wait from a key or mouse press to the next callback.** Uncapped 1x alone delivered the most callbacks, but also the longest callback gap. Input priority can push Pace above its 240 target.

| Mode | rAF/s | 1% Low | Key press ms | Mouse press ms | Gaps >16.67 ms | Max gap ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Chrome 159 | 120.0 | 96.85 | 6.12 | 6.45 | 0 | 10.6 |
| Mono Sync | 120.0 | 96.85 | 6.58 | 6.75 | 0 | 16.6 |
| Mono Uncapped 1x | 679.5 | 234.13 | 1.40 | 1.60 | 8 | 86.6 |
| Mono Uncapped 1x + Pace 240 | 250.2 | 161.64 | 1.00 | 1.10 | 3 | 19.5 |

Rates and input times are medians of four runs per mode. Gap counts and maxima cover all four runs. These are page callbacks and synthetic inputs. Displayed FPS, physical input latency and live gameplay may differ. [Method and commands](#reproduce-the-input-comparison-on-macos) · [Results by run](bench/chrome-input.csv)

## Restart timing

In eight single-player restarts, temporarily skipping Adaptive Pace waits increased the median longest callback gap from 178.5 to 187.1 ms. Mono keeps the existing scheduling behavior. In a separate local Orbit test, spreading pixel work across frames reduced the longest gap from 184.3 to 4.3 ms and added 6.3 ms to processing. That approach requires changes in the game. [Methods and results (Korean)](bench/restart-timing.md)

### Font reuse

**Research only.** Released builds do not reuse font objects. In one 3D web game, reusing two previously loaded fonts shortened the frame interval that included font setup by **61%**. The longest pause during restart stayed around 171 ms.

| Median of 3 restarts | New font objects | Reused font objects |
| --- | ---: | ---: |
| Two font calls combined, including data comparison | 80.6 ms | 3.1 ms |
| Frame interval containing both calls | 127.5 ms | 49.8 ms |
| Longest frame interval in the first 4 seconds | 171.4 ms | 171.6 ms |

[Experiment details (Korean)](https://github.com/younghyundev/mono-browser/blob/61d256ce4b4ac047cf0b8ac28dc86cbd4dd0683e/bench/font-reuse.md) · Three restarts per setting in Mono on an Apple M4 Pro, Uncapped at 1×. This test measured restart delays only.

## Updates

Install version 0.4.0 or later manually once. Earlier releases cannot check for updates.

- **macOS** — Move Mono Browser to Applications. In the **Mono Browser** menu, enable **Automatically Check for Updates** or choose **Check for Updates…**. Automatic checks are off initially.
- **Windows** — Use **Mono-Windows-x64-Setup.exe** for a per-user installation. Choose **Updates** to check now and toggle **Auto: Off / On** for scheduled checks on future launches. Updating from a portable ZIP installs a separate copy. Launch the installed copy from Start.

Sparkle and WinSparkle check GitHub Releases and verify the downloaded package using the embedded Ed25519 public key. You decide when to install. Save your game before restarting. The update signature is separate from Apple notarization and Windows publisher signing.

## Get started

Enter a game URL in the address bar and press Enter. URLs without a scheme use HTTPS. On macOS, the address bar is the only control in the window. Use the menu bar at the top of the screen for the other controls. Windows uses a toolbar.

**Game → Game Focus Mode** (macOS, off at launch) sends Control + ↑, ← or → as plain arrows while Mono is active. This helps avoid Mission Control and Spaces shortcuts. Games receive the arrows without the Control modifier. The filter pauses when you switch apps and resumes on return. Select the item again to turn it off. If needed, allow Mono Browser in **System Settings → Privacy & Security → Accessibility** and retry. The filter leaves ⌘Tab, ⌘Q, trackpad gestures and other shortcuts alone. The filter does not record keystrokes or change system shortcuts.

The macOS menu uses the first supported language in your preferences (English or Korean) at launch and defaults to English. **Go** contains address selection (⌘L), opening the entered address, Back (⌘[), Reload (⌘R), **Library**, and adding or removing favorites (⌘D). **View** contains fullscreen (F11), compact and restore, the performance HUD, mute (⇧⌘M), and the start screen. **Game** contains Game Focus Mode, rendering modes, V8 settings, scale controls, Pace settings, memory collection, and Orbit.

On Windows, use **Library**, **Save**, and **Remove** to manage game URLs on this device. **HUD** shows the top document’s rAF rate, 1% Low, P95 and longest interval, and time from the latest key or mouse button press to the next callback, updated every second. **Mute** toggles game audio. **Orbit** opens an offline WebGL 2 benchmark. F11 toggles fullscreen and hides the toolbar. Mac keyboard settings may require Fn + F11.

On macOS, choose **View → Start Screen** and select **Monochrome Rays** (default), **Red Circuit**, or **Blue Chrome**. The start screen changes immediately, or when you open **Go → Library** during a game. The selection persists across restarts and saved favorites appear below the image.

The browser has one window. Login or payment flows requiring a new window may be blocked. Favorites store complete URLs as plain text, so do not save addresses containing login tokens. On macOS they are stored in `~/Library/Application Support/Mono Browser/`. Existing GameBrowser favorites are copied to the new folder on first launch and the originals are preserved.

## Performance and display tips

Start with **Sync**. If the game stutters, try **Auto Scale** on macOS or **Auto** on Windows to adjust the rendering resolution while keeping the window size. If controls feel slow, compare **Sync** and **Uncapped** with the HUD in the same scene. Change one setting at a time.

### Rendering modes

Sync is the default and keeps the browser’s normal synchronization. Uncapped attempts to remove Chromium’s frame limit and can increase power use, heat, and stutter. On macOS choose a mode under **Game → Rendering Mode (Restart Required)**. On Windows click **Sync** or **Uncapped** to select the next mode. Quit the app completely and reopen it to apply the choice. The previous setting remains active while a restart is pending. Select the current mode again to cancel a pending change. The setting applies to all games.

On macOS, **Sync 1x** and **Uncapped 1x** use the corresponding mode with Chromium’s display scale set to 1. This can reduce the number of pixels rendered on Retina displays. Text and images may look softer. The result depends on window size and the game’s own resolution settings. See the [Retina scaling comparison](bench/kart-scale.md).

On macOS, **Uncapped 1x + Full Pipeline (Experimental)** asks Chromium to run all compositor stages before drawing. To try it, select the mode, quit with ⌘Q, reopen Mono and select **Game → Pace (Uncapped) → Pace 240** on the game page. This applies to all sites and can substantially increase CPU and power use. In a short Orbit check without input, combined CPU use rose from about 63% to 281% (100% per core). To revert, select **Uncapped 1x** and restart. See the [Orbit comparison](bench/full-pipeline.md).

For lower CPU use, choose **Uncapped 1x**, restart and select **Pace 240** on the game page. After repeated slow callbacks, this mode uses a timer and short checks between tasks to schedule the next update. In a before-and-after test of Uncapped 1x, median CPU use fell from 68.1% to 60.8%, while gaps over 16.67 ms rose from two to four across three runs. In [paired Orbit tests](bench/pace-cpu.md), average callback rates were similar to Full Pipeline, but Full Pipeline kept the slowest 1% of callbacks more consistent.

### Performance presets (macOS)

Choose **Game → Rendering Mode → Uncapped 1x**, quit with ⌘Q and reopen Mono. If you already use an Uncapped mode, open an HTTP or HTTPS game page and choose **Game → Performance Presets**.

| Preset | Pixel ratio | Pace |
| --- | ---: | --- |
| Best Quality | 1.5x | Match Display Rate |
| Balanced | 1.25x | Pace 240 Low Latency |
| Best Performance | 1x | Pace 240 Low Latency |

Each preset turns off Auto Scale and applies both settings immediately. Use **Custom** to change scale alone or **Game → Pace (Uncapped)** to change pacing alone. Default Scale follows your rendering mode and display. Choose **Game → Save Performance Settings for This Site** to keep the combination for future visits.

Games that scale with device pixel ratio draw roughly 56% more pixels at 1.25x and 125% more at 1.5x compared with 1x. The effect on clarity and GPU load varies by game.

**Single-player results** showed a similar callback rate for Balanced and Best Performance, with about 57% more canvas pixels on Balanced. Best Performance held up better during the slowest 1% of intervals.

| Preset | Game canvas | Callbacks/s | 1% low (callbacks/s) |
| --- | ---: | ---: | ---: |
| Best Quality | 1904 × 1071 | 120.5 | 106.8 |
| Balanced | 1584 × 891 | 239.9 | 152.5 |
| Best Performance | 1264 × 711 | 240.5 | 179.0 |

One muted game on an M4 Pro with a 120 Hz display, Uncapped 1x and a 1280 × 717 viewport. We replayed the same inputs in Best Performance, Balanced and Best Quality order, then in reverse. Each row shows the median of two 10.12-second samples. Callback rates can differ from displayed FPS. [All six runs](bench/mac-presets.csv)

### Auto Quality (experimental, macOS)

Choose **Game → Auto Quality (Experimental)** to start at 1.25x. To keep the pacing of the Balanced preset, select **Balanced** first, then turn on Auto Quality. The menu shows the current scale. Selecting a preset or fixed scale stops automatic adjustment. **Save Performance Settings for This Site** restores the mode at 1.25x on the next visit.

On pages with a canvas, Mono checks callback intervals roughly every half second against the current Pace target or 60 callbacks/s if Pace is off. Two consecutive busy samples lower the scale one step. Roughly five steady seconds raise it one step. The steps are **0.85x, 1x, 1.25x and 1.5x**. If an upgrade fails quickly, Mono waits up to 15 steady seconds before retrying. Games may pause briefly when rebuilding a canvas after a scale change.

On an M4 Pro with a 120 Hz display we replayed the same muted single-player segment in **Balanced → Auto Quality → Auto Quality → Balanced** order. At 1280 × 717 with Uncapped 1x and Pace 240 Low Latency, both Auto Quality runs moved from 1.25x to 1.5x. Medians across two 10.12-second samples per mode were **239.8 vs 240.1 callbacks/s** and **162.2 vs 165.1 callbacks/s for the 1% low**, respectively. Run-to-run variation was too large to establish a reduction in stutter. [Four runs](bench/auto-quality.csv)

### Scale and window size

Choose **Game → Auto Scale** on macOS or **Auto** on Windows to keep the window size and start the page at 1x. Repeated slow frames lower the scale to 0.85x and then 0.675x. Auto restores one step after about five seconds of stable frame intervals. If it has to drop back soon after an upgrade, it waits for about ten stable seconds before retrying that scale, then about fifteen after another failed attempt. Text can become blurry as soon as Auto is enabled on Retina and other displays with a native scale above 1.

Click **A 1x**, **A .85**, or **A .675** to turn automatic adjustment off and return to the current rendering mode’s default scale. Auto stays active in the current window and starts its assessment at 1x on each new page. Use `--auto-dpr` to start with Auto enabled. Auto takes precedence when combined with `--low-dpr`.

Auto uses the top document’s canvas and browser update intervals. Its effect is limited when a canvas exists only inside a frame or a game fixes its own resolution. Switching scales can briefly interrupt the image. One or two late frames intentionally do not trigger a scale change. See [automatic scaling tests](bench/kart-auto.md).

On macOS, **Game → Medium Scale (DPR 0.85)** fixes the pixel scale at 0.85 while keeping the window size. It reduces GPU work from the default 1x while retaining more detail than the low setting. It turns off Auto and low scale. Select it again to restore the default. See [GPU wait and memory at different scales with Pace 288](bench/kart-steady.md).

Choose **Game → Low Scale (DPR 0.675)** on macOS or **DPR** on Windows to fix the page’s device pixel ratio at 0.675. Select it again to restore the previous scale. It stays active between pages without profiles. To enable it at launch, use `--low-dpr`. Auto and DPR cannot be active together. This helps games that resize their canvas with the scale, though text and images may blur and games with fixed internal resolutions may not change. The [pixel scale test](bench/kart-dpr.md) used macOS Uncapped 1x with Compact off.

In a normal window choose **View → Compact Window (864 × 486)** on macOS or **Compact** on Windows to set the game area to 864 × 486 without restarting. Use **Restore Window Size** or **Restore** to restore the previous size and position. First exit maximized or fullscreen mode. The size lasts for the current session. Use `--compact` to start small. These dimensions are logical units before display scaling. On Retina, choose Uncapped 1x and restart for the conditions in the [compact window test](bench/kart-compact.md). Text and game controls may become small.

### HUD and experimental controls

**1% Low** shows how slow the longest gaps were in the last one-second sample. Mono rounds intervals to 0.1 ms and converts the mean of the slowest 1% (rounded up to a whole number of intervals) to callbacks per second. Higher is better. For example, if the slowest two of 200 intervals average 20 ms, the HUD shows 50. One brief stall can shift this short sample considerably. The [Pace 240 timer comparison](bench/pace-tail.md) uses longer samples.

The HUD shows the time from the latest key press (**Key→rAF**) or mouse button press (**Mouse→rAF**) to the next update callback. **DOM** measures from the event timestamp to the page’s HUD listener and **Wait** measures from that listener to the next callback. Values are milliseconds and independent rounding can make their sum differ by 0.1 ms. Physical keyboard, mouse and monitor latency are excluded. Input values are not saved and events from text fields are excluded. Long frames over 33.33 ms are shown in orange. See the [Sync 1x input latency experiment](bench/key-latency.md).

On macOS, pause the game before choosing **Game → Request Memory Cleanup (Pause First)**. It requests one garbage collection from the current page and does not pause the game. In a [memory test](bench/kart-resident.md), update callbacks stopped for about 106 ms and memory savings diminished over time.

**Game → Clean Up Memory After 1 Minute in Background** is an optional macOS setting, off by default. Switch to another app or hide Mono for one minute to request one collection on the loaded HTTP or HTTPS page. Returning, navigating or switching this option off cancels a pending request. The setting persists after restart. Mono cannot tell whether a game is paused, so a game left running in the background may briefly stall. Pausing in the foreground or leaving the keyboard idle does not trigger cleanup. Use the manual command above for a paused game.

In a separate [Adaptive Pace memory test](bench/adaptive-memory.md), median renderer RSS grew by 209 MiB across eight restarts. During a pause, renderer RSS fell by 766 MiB over a 30-second observation window before manual cleanup. The request interrupted callbacks for 113.5 ms. Pace now releases oversized callback lists after demand drops. The measured savings came from a synthetic burst of 250,000 callbacks.

**V8 compiler comparison.** In four single-player restarts per setting, disabling Maglev increased the median longest callback gap from 187.15 to 194.70 ms. Play stayed near 286 callbacks/s. Mono keeps the default compiler settings. [Game and local test results (Korean)](bench/v8-tiers.md)

On macOS, **Game → V8 64 MiB (Experimental)** raises the semi-space size limit for young objects. Across four Balanced runs per setting, minor collections fell from 174 to 86 in total, but major collections rose from one to four. The median 1% low fell from 179.8 to 164.2 callbacks/s. Start with the default. Quit with ⌘Q and reopen to apply changes. Results differed from the [earlier 1x test](bench/kart-v8.md).

In a separate [16 MiB test](bench/v8-small.md), median GC time per 10.32-second replay rose from 33.65 to 49.82 ms. The median 1% low was 187.4 callbacks/s at the default and 185.4 at 16 MiB. Neither setting triggered a major collection in four runs each.

[Invisible animations and CPU use](bench/cpu-transition.md) · In six uncapped single-player runs, pausing two fully transparent animations reduced median process-tree CPU from 274% to 110% (one core is 100%). The 1% low also fell from 177.7 to 145.1 callbacks/s. Mono leaves page animations untouched.

Pace reuses eight callback slots and clears references on delivery or cancellation. In an isolated Mono test with four callbacks scheduling their successors for 2,000 ticks, median JS heap growth fell **49.0%, from 430,588 to 219,388 bytes**. The game trials did not establish lower overall memory use or higher FPS. [Game measurements and queue tests](bench/v8-balanced.md)

We kept the existing timing for 240 Low Latency. In four paired single-player trials, the median 1% low was 190.6 callbacks/s with existing timing and 176.3 with a 0.35 ms early window. Just three runs had gaps over 8.33 ms, too few to identify the cause. [Frame timing results](bench/pace-deadline.md)

**GPU buffering.** In four paired Orbit tests, the median peak scheduling wait was 1.25 ms with existing settings and 1.01 ms with double buffering requested. In six single-player runs, both modes reported 120 feedback groups/s. We kept the current settings because input timing and frame stability showed no consistent benefit. [GPU measurements](bench/gpu-queue.md)

**30-minute stability test.** Across 74 restarts of a single-player scene, median 1% low was 170.4 callbacks/s in the first ten runs and 182.9 in the last ten. Renderer RSS rose by 912 MiB between those groups. The 30:35 session included 12:44 of measured gameplay. All 74 macOS thermal samples were nominal. [Method and memory results](bench/long-session.md)

### Site performance profiles

1. Open an HTTP or HTTPS site and choose a scale mode and, optionally, a Pace target.
2. Select **Game → Save Performance Settings for This Site** on macOS or **Profile** on Windows. Save again to replace the settings. The Windows button changes to **Update**.
3. Reload or revisit the site to restore the profile. Auto saves the adaptive mode, not its current scale. Choose **Game → Delete Performance Settings for This Site** on macOS or **Clear** on Windows to remove the profile, restore the startup scale and turn Pace off.

Profiles are keyed by scheme, host and port. Paths on the same origin share a profile. Subdomains use separate profiles. Mono stores origins and settings in plain text in the local `site-profiles.txt` file, excluding paths and queries. When leaving a profiled site, Mono applies the next site’s profile or the startup scale.

Rendering mode and V8 settings apply to the whole app. In Sync, Mono applies only the saved scale and preserves the Pace target for the next Uncapped session.

### Pace (experimental)

Restart in any **Uncapped** mode. Open an HTTP or HTTPS game page. On macOS choose **Game → Pace (Uncapped)**. On Windows click **Pace** to cycle through 120, 240, 240 LL, 288, Adaptive, Display and off. On either platform, click the game area to use the shortcuts below.

**Pace 240 Low Latency (Experimental)** is available from the Pace menu on macOS and as **P 240 LL** on Windows. It lets key and mouse button changes advance the next callback to a target of 0.4 ms after the previous one, down from 1.5 ms. Shift+F8 selects regular Pace 240. You can save either option per site. [Current timing results](bench/pace-040.md) · [Earlier timing and CPU measurements](bench/low-latency.md)

**Match Display Rate (Experimental)** uses the screen's reported refresh rate as the target for page callbacks. Choose it in the Pace menu or cycle to **D 120** on Windows (the number follows your screen). Mono checks the window's screen every second and saves the mode per site. macOS supplies the maximum rate and Windows supplies the current display mode. The target range is 60–288 callbacks/s with a fallback of 120. This does not synchronize frames to the monitor. In a short 120 Hz game test, CPU use fell by about 11.5% relative to 240 LL as the callback rate dropped from 240 to 120 per second. [CPU and presentation measurements](bench/display-rate.md)

**Adaptive Pace (Experimental)** starts at 240 and moves between 120, 180, 240 and 288 callbacks per second as the workload changes. It keeps the low-latency input setting. Select it in the Pace menu or cycle to **P Auto** on Windows. You can save it per site. In an earlier test of one 3D game (12 runs per mode), 240 LL delivered 240.4 callbacks/s with a 1% Low of 188.8. The original Adaptive Pace reached 275.9 callbacks/s with a 1% Low of 167.9.

Adaptive Pace now accepts a browser tick up to 0.5 ms early at 240 and 288. In a separate comparison (four runs per version), median callback 1% Low rose from 168.6 to 192.6 while throughput stayed near 276 callbacks/s. These figures describe callback timing. Displayed FPS was not measured. [Measurements and limitations](bench/adaptive-pace.md)

Pace adjusts animation callbacks on the main page. Actual display rates vary. Games using embedded frames, workers or previously cached callbacks may be unaffected. If a game behaves unexpectedly, turn Pace off, update any saved profile and reload.

| Shortcut | Mode | Target callbacks per second |
| --- | --- | --- |
| Shift+F7 | Pace 120 | 120 |
| Shift+F8 | Pace 240 | 240 |
| Shift+F9 | Pace 288 (experimental) | 288 |

Select the active mode again to turn it off. Switching targets takes effect immediately. Reloading restores saved Pace settings or turns Pace off if none are saved. All Pace modes bring the next callback forward when you press or release a key or mouse button. Mouse movement does not trigger this behavior. See [keyboard and mouse timing](bench/pace-input.md) and [Pace startup measurements](bench/pace-startup.md).

## Orbit benchmark

Open Orbit, press the benchmark start button, and leave its window unobscured for about 30 seconds. Each stage has a three-second warmup followed by 12 seconds of measurement. Orbit plays no audio and fetches no external assets.

| Stage | Render resolution | Instances | Triangles submitted per frame |
| --- | --- | --- | --- |
| 1 | 1280 × 720 | 960 | 215,040 |
| 2 | 1920 × 1080 | 4,800 | 1,075,200 |

Rotating asteroids are submitted in one instanced draw call with depth testing, back-face culling, and lighting shaders. Actual pixel work depends on occluded faces and objects outside the camera.

Average rAF/s converts the arithmetic mean interval to a rate. 1% Low converts the mean of the slowest 1% of intervals to a rate. P95 and P99 are the 95th and 99th percentile frame intervals, where shorter is more stable. The displayed long-interval count includes intervals more than 0.05 ms over a 30 Hz interval. Reports show a ratio.

HUD and Orbit measure requestAnimationFrame intervals. They do not directly measure a game engine’s internal FPS, GPU completion, actual display output, or input latency. See the [Apple M4 Pro results](bench/2026-12-21.md) and [web game benchmark](bench/racing-2026-12-21.md). Results depend on the tested hardware, workload, and settings.

## Performance reports

The following tests cover a single game on specific hardware. Results may vary across games and devices. See the [single-player comparison with Chrome](bench/game-compare.md) for the matched runs.

- [Rendering modes and input](bench/kart-input.md) · [GPU waits](bench/kart-boost.md) · [GPU command timing](bench/kart-gpu.md)
- [Compositing and GPU load](bench/kart-load.md) · [Input timing](bench/kart-pacing.md) · [macOS comparison](bench/kart-signed.md)
- [Repeated sessions and memory](bench/kart-endurance.md) · [Callback scheduling](bench/kart-batch.md) · [Pace 288](bench/kart-288.md) · [Chromium presentation feedback](bench/kart-presentation.md)

To summarize existing local traces, run `python bench/gpu_wait.py bench/runs/gpu-20261221/*.json`.

The optional [Rust trace analyzer](bench/trace-analysis/README.md) shows which tasks overlapped the slowest 1% of callbacks in marked Chromium traces. Processing two local logs (258 MB total) took a median of 0.958 s with one worker and 0.504 s with two. These timings measure offline analysis only. In the two longest gaps, 15.907 and 16.972 ms elapsed between the native frame request and callback execution. Both overlapped a pending compositor deadline.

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

### Reproduce the input comparison on macOS

Use the Mono build and Pace source from the same revision. The published [per-run results](bench/chrome-input.csv) used Mono `ac0cc3c` (Chromium 156), Chrome 159.0.8154.108 and macOS 26.7.4. Install Google Chrome in Applications and run these commands from the project root in the build environment.

```sh
python -m pip install websocket-client
python bench/pace_input.py --compare --count 120 > comparison.csv
python bench/compare_report.py comparison.csv
```

Both apps load the same local Orbit WebGL 2 scene with 960 instances, a 1280 × 720 render buffer and an emulated 960 × 640 viewport at DPR 1. Sync uses Mono’s default startup settings. Uncapped starts in 1x mode. The driver checks the emulated viewport, DPR and canvas dimensions before each run. Each run uses a fresh, muted profile with background throttling disabled. The four configurations rotate through all four starting positions. Pace uses the scheduler from the source tree on top of Uncapped 1x.

After a one-second warmup, DevTools sends 120 key presses and 120 left clicks per run, each with a release. The driver waits 12–27 ms before each event, using the same random seed within each round. Timing starts at the synthetic event timestamp and ends at the next animation callback. The CSV repeats each run’s callback metrics across its four event rows. The report counts each run once. Long gaps exceed 1/60 second.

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
