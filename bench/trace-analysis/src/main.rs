mod timeline;
use serde::{
    de::{Error, SeqAccess, Visitor},
    Deserialize, Deserializer,
};
use std::{env, fmt, fs::File, io::BufReader, path::Path, thread};

#[derive(Deserialize)]
struct Trace {
    #[serde(rename = "traceEvents", deserialize_with = "read_events")]
    samples: Samples,
}

#[derive(Deserialize)]
struct Event {
    args: Option<Box<serde_json::value::RawValue>>,
    name: Option<String>,
    ph: Option<String>,
    ts: Option<f64>,
    dur: Option<f64>,
    pid: Option<i64>,
    tid: Option<i64>,
}

type Thread = (i64, i64);
#[derive(Default)]
struct Samples {
    timeline: timeline::Timeline,
    renderer: Option<Thread>,
    frames: Vec<f64>,
    spans: Vec<(usize, Option<Thread>, f64, f64)>,
}

impl Samples {
    fn add(&mut self, e: Event) -> Result<(), &'static str> {
        self.timeline.add(&e);
        let thread = e.pid.zip(e.tid);
        let kind = match (e.name.as_deref(), e.ph.as_deref()) {
            (Some("mono.frame"), Some("I" | "i")) => {
                let id = thread.ok_or("missing marker thread")?;
                if self.renderer.replace(id).is_some_and(|old| old != id) {
                    return Err("multiple marker threads");
                }
                self.frames.push(e.ts.ok_or("missing marker timestamp")?);
                return Ok(());
            }
            (Some("MinorGC" | "MajorGC"), Some("X")) => 0,
            (Some("FunctionCall"), Some("X")) => 1,
            (Some("CommandBufferProxyImpl::WaitForGetOffset"), Some("X")) => 2,
            (Some("IOSurfaceImageBacking::WaitForCommandsToBeScheduled"), Some("X")) => 3,
            _ => return Ok(()),
        };
        let start = e.ts.ok_or("missing event timestamp")?;
        let duration = e.dur.ok_or("missing event duration")?;
        if duration < 0. || !(start + duration).is_finite() || (kind != 3 && thread.is_none()) {
            return Err("invalid event duration or thread");
        }
        self.spans.push((kind, thread, start, start + duration));
        Ok(())
    }

    fn report(mut self, skip: usize, run: usize) -> Result<String, &'static str> {
        self.frames.sort_by(f64::total_cmp);
        self.frames.dedup();
        let frames = self
            .frames
            .get(skip..)
            .filter(|v| v.len() >= 2)
            .ok_or("need two distinct mono.frame markers after skip")?;
        let mut gaps: Vec<_> = frames.windows(2).map(|w| (w[0], w[1] - w[0])).collect();
        gaps.sort_by(|a, b| b.1.total_cmp(&a.1));
        let slow = &gaps[..gaps.len().div_ceil(100)];
        let low = 1e6 * slow.len() as f64 / slow.iter().map(|g| g.1).sum::<f64>();
        self.spans
            .retain(|&(kind, id, _, _)| kind == 3 || id == self.renderer);
        self.spans.sort_unstable_by(|a, b| a.2.total_cmp(&b.2));
        // Merge once, including a union across all four categories.
        let mut groups: [Vec<(f64, f64)>; 5] = Default::default();
        for (kind, _, left, right) in self.spans {
            for k in [kind, 4] {
                match groups[k].last_mut() {
                    Some((_, end)) if left <= *end => *end = end.max(right),
                    _ => groups[k].push((left, right)),
                }
            }
        }
        self.timeline.sort();
        let renderer = self.renderer.ok_or("missing marker thread")?;
        let mut out = String::new();
        for &(a, gap) in slow {
            let [gc, js, command, surface, union] = groups.each_ref().map(|spans| {
                let first = spans.partition_point(|&(_, end)| end <= a);
                spans[first..]
                    .iter()
                    .take_while(|&&(start, _)| start < a + gap)
                    .map(|&(start, end)| end.min(a + gap) - start.max(a))
                    .fold(0.0, |a, b| a + b)
                    / 1000.
            });
            out.push_str(&format!(
                "{run},{},{low:.3},{:.3},{:.3},{gc:.3},{js:.3},{command:.3},{surface:.3},{:.3},{}\n",
                gaps.len(),
                (a - frames[0]) / 1000.,
                gap / 1000.,
                (gap / 1000. - union).max(0.), self.timeline.columns(renderer,a,a+gap)
            ));
        }
        Ok(out)
    }
}

fn read_events<'de, D: Deserializer<'de>>(d: D) -> Result<Samples, D::Error> {
    struct Events;
    impl<'de> Visitor<'de> for Events {
        type Value = Samples;
        fn expecting(&self, f: &mut fmt::Formatter) -> fmt::Result {
            f.write_str("trace event array")
        }
        fn visit_seq<A: SeqAccess<'de>>(self, mut seq: A) -> Result<Samples, A::Error> {
            let mut samples = Samples::default();
            while let Some(e) = seq.next_element()? {
                samples.add(e).map_err(A::Error::custom)?;
            }
            Ok(samples)
        }
    }
    d.deserialize_seq(Events)
}

fn analyze(path: &Path, skip: usize, run: usize) -> Result<String, String> {
    let file = File::open(path).map_err(|e| e.to_string())?;
    let trace: Trace = serde_json::from_reader(BufReader::with_capacity(65536, file))
        .map_err(|e| e.to_string())?;
    trace.samples.report(skip, run).map_err(String::from)
}

fn main() -> Result<(), String> {
    let mut args = env::args().skip(1);
    let mut jobs = thread::available_parallelism()
        .map_or(1, usize::from)
        .min(4);
    let mut skip = 0;
    let mut paths = vec![];
    while let Some(arg) = args.next() {
        match arg.as_str() {
            "--jobs" | "--skip" => {
                let n = args
                    .next()
                    .and_then(|v| v.parse::<usize>().ok())
                    .ok_or(format!("invalid {arg}"))?;
                if arg == "--jobs" {
                    jobs = n
                } else {
                    skip = n
                }
            }
            _ if arg.starts_with('-') => return Err(format!("unexpected option {arg}")),
            _ => paths.push(arg),
        }
    }
    if paths.is_empty() || !(1..=32).contains(&jobs) {
        return Err("usage: mono-trace [--jobs 1..32] [--skip N] TRACE.json ...".into());
    }
    let mut reports = vec![];
    for chunk in paths.chunks(jobs) {
        let offset = reports.len();
        thread::scope(|s| -> Result<(), String> {
            let handles: Vec<_> = chunk
                .iter()
                .enumerate()
                .map(|(i, p)| {
                    s.spawn(move || {
                        analyze(Path::new(p), skip, offset + i + 1).map_err(|e| format!("{p}: {e}"))
                    })
                })
                .collect();
            for handle in handles {
                reports.push(handle.join().map_err(|_| "worker failed")??);
            }
            Ok(())
        })?;
    }
    println!("run,intervals,low_hz,start_ms,gap_ms,gc_ms,js_ms,command_wait_ms,surface_wait_ms,uncovered_ms,pre_request_ms,request_to_fire_ms,fire_to_marker_ms,request_to_due_ms,deadline_lag_ms,no_updates_before_request");
    for report in reports {
        print!("{report}");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{json, Value};

    fn marker(ts: i64) -> Value {
        json!({"name":"mono.frame","ph":"I","pid":1,"tid":2,"ts":ts})
    }
    fn parse(events: Vec<Value>) -> serde_json::Result<Trace> {
        serde_json::from_value(json!({"traceEvents":events}))
    }
    #[test]
    fn overlap_clips_nested_spans_and_counts_uncovered_once() {
        let trace=parse(vec![marker(10000), marker(0),marker(0),
            json!({"name":"MajorGC","ph":"X","pid":1,"tid":2,"ts":-1000,"dur":5000}),
            json!({"name":"MinorGC","ph":"X","pid":1,"tid":2,"ts":1000,"dur":1000}),
            json!({"name":"MinorGC","ph":"X","pid":3,"tid":2,"ts":0,"dur":10000}),
            json!({"name":"FunctionCall","ph":"X","pid":1,"tid":2,"ts":2000,"dur":4000}),
            json!({"name":"IOSurfaceImageBacking::WaitForCommandsToBeScheduled","ph":"X","pid":3,"tid":4,"ts":9000,"dur":3000}),
        ]).unwrap();
        assert_eq!(
            trace.samples.report(0, 1).unwrap(),
            "1,1,100.000,0.000,10.000,4.000,4.000,0.000,1.000,3.000,,,,,,\n"
        );
    }

    #[test]
    fn rounds_up_tail_and_excludes_warmup() {
        let mut events = vec![marker(-100000)];
        events.extend((0..=101).map(|i| marker(i * 1000)));
        let rows = parse(events).unwrap().samples.report(1, 2).unwrap();
        assert_eq!(rows.lines().count(), 2);
        assert!(rows.starts_with("2,101,1000.000,0.000,1.000,"));
    }

    #[test]
    fn rejects_bad_samples() {
        let mut other = marker(500);
        other["tid"] = json!(9);
        assert!(parse(vec![marker(0), other]).is_err());
        assert!(parse(vec![marker(0), marker(1)])
            .unwrap()
            .samples
            .report(1, 1)
            .is_err());
        assert!(parse(vec![
            json!({"name":"MinorGC","ph":"X","pid":1,"tid":2,"ts":2,"dur":-1})
        ])
        .is_err());
    }
}
