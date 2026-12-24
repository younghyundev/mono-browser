# Thirty-minute single-player stability test

One muted Mono session ran for **30 minutes 35 seconds** on an Apple M4 Pro. We restarted the same WebGL scene 74 times. Active measurement windows totaled **12 minutes 44 seconds**. The remaining time includes restarts, sampling and pauses. This setup emphasizes resource turnover during repeated loads. An uninterrupted game can behave differently.

## Early and late runs

[Per-run results](long-session.csv) use medians for the first and last ten runs, except gap counts, which are totals. The active windows all used the same input sequence.

| Metric | Runs 1–10 | Runs 65–74 |
| --- | ---: | ---: |
| Callbacks/s | 240.17 | 240.37 |
| 1% low (callbacks/s) | 170.4 | 182.9 |
| P99 callback gap (ms) | 5.3 | 5.2 |
| Gaps over 1/120 s | 14 | 14 |
| Gaps over 1/60 s | 0 | 0 |
| Key to callback (ms) | 2.15 | 1.90 |
| Process tree CPU (%) | 219.4 | 207.7 |
| Process tree RSS (MiB) | 3,726 | 4,679 |
| Renderer RSS (MiB) | 3,027 | 3,939 |
| GPU process RSS (MiB) | 230 | 233 |
| Used JS heap (MiB) | 287 | 319 |

The longest active callback gap was 16.0 ms. Reloads were different, with 222 gaps over 50 ms and a maximum of 198.9 ms. The 1% low varied from 132.8 to 190.3 across runs. The early and late medians show no sustained deterioration in this session. They do not establish a performance gain.

Renderer RSS grew by 912 MiB between the two groups, while used JS heap grew by 32 MiB. RSS peaked at 4,041 MiB for the renderers. It sometimes fell between restarts. Summing RSS can count shared pages more than once. RSS growth alone cannot identify which allocations were retained or prove a leak.

## Method

- The installed macOS build used a fresh profile, default V8 settings, Uncapped 1x, 1.25× page scale and fixed 240 Low Latency. The viewport was 1280 × 717 and the main canvas was 1584 × 891. The scheduler stayed active through all restarts. We excluded the initial load.
- Each cycle included a 13-second restart window followed by a 10.32-second active window with five key presses. We sampled resident memory and the page heap after each run. No explicit memory collection was requested during the 74 runs.
- The [analyzer](endurance.py) computes 1% low as the reciprocal of the mean of the longest 1% of positive callback intervals in seconds, rounding the sample count up. Intervals crossing the window edges are included. These are page callback measurements. They do not measure display FPS.
- CPU covers the browser process tree during the input sequence and capture, with one core at 100%. All 74 post-run macOS thermal samples were nominal (0). These point samples cannot rule out transient changes or measure chip temperature.
- To analyze compatible local traces, use `python bench/endurance.py --stability run*.json`. The option adds 1% low, CPU percent and thermal state to the existing report. The published CSV keeps the relevant columns. Raw traces and screenshots are excluded.

## After pausing

We kept the same page paused for another two minutes. During the first 60 seconds, renderer RSS fell from 3,885 to 3,838 MiB. We then made one explicit `HeapProfiler.collectGarbage` request in the disposable test profile. [Pause samples](long-pause.csv) show 3,140 MiB three seconds after the request and 3,197 MiB after a minute. That last sample was 641 MiB below the pre-request reading. The used JS heap was only 5 MiB lower at that point.

The call took 123.8 ms and the longest callback gap around it was 124.7 ms. This single trial has no matching control for the second minute. It shows that some memory was reclaimable, without establishing how much the browser would have released on its own. We left the runtime unchanged because an automatic collection could interrupt gameplay.

## Optional macOS background cleanup

The long session above predates the opt-in setting. With **Game → Clean Up Memory After 1 Minute in Background** enabled, Mono requests one collection after 60 seconds away from a loaded HTTP(S) page. It cancels the pending timer on return, navigation, manual cleanup or disabling the option. An already dispatched request cannot be cancelled. A game running in the background may briefly stall. Foreground inactivity alone never triggers this option.

Run `python bench/check_background_cleanup.py` on macOS with Accessibility access. The test uses a disposable profile and a muted local page. On the installed build, a discarded 64 MiB test buffer was released after 60.14 seconds and the page marker survived. This measures the buffer's backing store, not an equivalent reduction in process RSS.

A separate single off/on comparison hid the same test window for about 60 seconds per condition. Without cleanup the buffer remained allocated. With cleanup it was released. After showing the window, we requested 60 callbacks. The wait to the first callback was 864.4 ms off and 869.2 ms on. The longest of the following 59 intervals was 12.9 ms off and 12.1 ms on. The test window was visible but not frontmost in either case. This test cannot establish latency when switching back to a game.
