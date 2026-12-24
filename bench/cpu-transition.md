# CPU changes during repeated play

The [previous 30-minute series](long-session.csv) ranged from 199.7% to 226.2% process-tree CPU across 74 replays. Its biggest change between consecutive runs was 11.5 percentage points. The [smaller V8 heap test](v8-small.md) later showed jumps above 270% with both heap configurations. The sessions differed, so we ran a new within-session comparison.

## Setup

One disposable muted Mono profile on macOS, default V8 settings with precise memory reporting, Uncapped 1x, fixed 1.25x scale and Pace 240 Low Latency. The viewport was 1280 × 717 and the game canvas was 1584 × 891. After one warm-up we restarted the same single-player scene eight times, replaying five synthetic key presses each time. Screenshots and trace decoding occurred after CPU sampling.

The [replay CSV](cpu-transition.csv) lists the warm-up first (row 1), then the eight restarts. We enabled DevTools timeline, V8 GC and user timing tracing on restarts 2, 3, 5 and 8. All runs used the Performance domain. Each CPU sample spans about 10.7 seconds. Frame statistics use a nested 10.32-second window. The 1% low is the reciprocal of the mean of the slowest 1% of positive callback intervals, rounded up.

Run `python bench/cpu_transition.py warm.json run*.json` on private captures in replay order. Use [snapshot and difference](cpu_transition.py) around the replay, plus thread_snapshot on the renderer PIDs at each end and thread_rates with elapsed seconds. These counters extend the CPU-only game comparison format with the scale and canvas size, trace status and performance metrics. The tool exports numeric aggregates.

One core is 100%. Browser, renderer, GPU process and other CPU sum to the process-tree total before rounding. GPU process CPU measures host work. The page and thread counters overlap process totals. Thread groups include only threads observed at both boundaries. Script and task durations are elapsed time percentages and can overlap. Renderer RSS sums both processes and can double-count shared pages. Node counts include objects that may no longer be attached to the document.

## Which process changed?

| Metric | Warm-up | Trace off (4) | Trace on (4) |
| --- | ---: | ---: | ---: |
| Process tree CPU (%) | 162.4 | 273.6 | 274.1 |
| Renderer CPU (%) | 118.5 | 147.0 | 148.5 |
| Renderer main threads (%) | 91.6 | 64.4 | 69.9 |
| Renderer compositor threads (%) | 16.1 | 75.9 | 75.1 |
| GPU process CPU (%) | 34.4 | 114.5 | 113.8 |
| Renderer RSS (MiB) | 2665 | 3301 | 3292 |
| Page callbacks/s | 239.9 | 239.9 | 240.4 |

The restart columns show medians. The increase was already present on the first restart before we turned on tracing. The renderer main thread used less CPU while the compositor and GPU process used more. A count of 31,641 nodes sometimes fell back to 768 without CPU returning to the warm-up level.

## Reversible check in the pause menu

Two 1.6-second transform animations continued to run under an ancestor with zero opacity. We paused just those two animations using the Web Animations API, then resumed them. Each condition had a three-second CPU sample followed by a short Chromium trace. Counts below are raw event counts over the listed duration, so compare rates across traces.

| Metric | Running | Paused | Resumed |
| --- | ---: | ---: | ---: |
| Process tree CPU (%) | 219.5 | 86.4 | 227.4 |
| Renderer compositor CPU (%) | 76.9 | 3.7 | 76.6 |
| Viz compositor CPU (%) | 44.5 | 2.5 | 43.5 |
| Trace duration (ms) | 352.356 | 357.910 | 359.407 |
| Renderer Scheduler::BeginFrame | 7006 | 86 | 6904 |
| LayerTreeHostImpl::DidNotProduceFrame | 6921 | 86 | 6817 |
| DrawFrame | 85 | 86 | 87 |
| Submission start events | 85 | 86 | 87 |
| GPU swap calls | 85 | 87 | 87 |

Renderer scheduling dropped from about 19,900 to 240 events per second and returned to about 19,200. Submission starts stayed near 240 per second. Trace stages are independent counts and do not pair one-to-one. The browser was running uncapped. These figures describe scheduling activity and cannot establish actual screen refresh or hardware utilization.

## Repeated play with and without the two animations

In the same profile, six further restarts used no trace capture. We waited 12 seconds after restart and verified that exactly two running 1600 ms transform animations on div elements had ancestors with computed opacity zero. We paused those animations on selected runs, waited one second and replayed the same input. Both objects still had the expected state after each replay. We resumed the paused animations before the next restart. No application settings changed.

The [six replays](cpu-animations.csv) used paused, running, running, paused, running, paused order. Recreate the table source with `python bench/cpu_transition.py --animation-study p1.json r2.json r3.json p4.json r5.json p6.json` using the local capture format above. Values are medians of three runs per condition.

| Metric | Running | Paused |
| --- | ---: | ---: |
| Process tree CPU (%) | 274.0 | 109.6 |
| GPU process CPU (%) | 112.8 | 25.5 |
| Renderer compositor CPU (%) | 74.5 | 2.7 |
| Renderer RSS (MiB) | 3453 | 3452 |
| Callbacks/s | 240.3 | 239.7 |
| 1% low (callbacks/s) | 177.7 | 145.1 |
| Key to callback (ms) | 2.2 | 1.9 |
| Longest gap per run (ms) | 6.1 | 11.6 |

## Local reproduction and decision

Run `python bench/transparent_animation.py` on macOS with a local build, or pass `--exe` with the path to the Mono executable. The muted Orbit probe creates two animated bars, makes their parent transparent and alternates animation states in a disposable profile. In [four three-second samples](cpu-orbit.csv), running animations used 167–225% CPU compared with 59–61% paused. Callback rates stayed near 240/s. Both paused samples had a lower 1% low than either running sample.

Invisible animations drove excess compositor work in these uncapped tests. This explains the elevated CPU in the measured session. It does not explain the memory growth or prove that earlier sessions had the same trigger. The small samples and slightly different game positions limit frame timing comparisons. Pausing arbitrary page animations could also affect page logic. Mono leaves them untouched.
