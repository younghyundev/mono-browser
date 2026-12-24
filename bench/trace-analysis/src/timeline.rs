use super::{Event, Thread};
use serde_json::Value;

#[derive(Default)]
pub struct Timeline(Vec<(f64, Thread, Action)>);

enum Action {
    Request(String, i64),
    Fire(String, i64, f64),
    Schedule(Option<f64>),
    Deadline,
    Begin,
    NoUpdates,
}

impl Timeline {
    pub fn add(&mut self, event: &Event) {
        let (Some(ts), Some(thread), Some(name)) =
            (event.ts, event.pid.zip(event.tid), event.name.as_deref())
        else {
            return;
        };
        let args = || {
            event
                .args
                .as_ref()
                .and_then(|raw| serde_json::from_str::<Value>(raw.get()).ok())
        };
        let action = match (name, event.ph.as_deref()) {
            ("RequestAnimationFrame", Some("I" | "i")) | ("FireAnimationFrame", Some("X")) => {
                let Some(data) = args() else { return };
                let (Some(frame), Some(id)) =
                    (data["data"]["frame"].as_str(), data["data"]["id"].as_i64())
                else {
                    return;
                };
                if name == "RequestAnimationFrame" {
                    Action::Request(frame.to_owned(), id)
                } else {
                    let Some(duration) = event.dur else { return };
                    Action::Fire(frame.to_owned(), id, ts + duration)
                }
            }
            ("Scheduler::ScheduleBeginImplFrameDeadline", Some("X")) => {
                let deadline = args().and_then(|v| {
                    if v["deadline mode"] == "BeginImplFrameDeadlineMode::LATE" {
                        v["new deadline"].as_f64()
                    } else {
                        None
                    }
                });
                Action::Schedule(deadline)
            }
            ("Scheduler::OnBeginImplFrameDeadline", Some("X")) => Action::Deadline,
            ("Scheduler::BeginFrame", Some("X")) => Action::Begin,
            ("Scheduler::BeginMainFrameAborted", Some("X"))
                if args()
                    .is_some_and(|v| v["reason"] == "CommitEarlyOutReason::kFinishedNoUpdates") =>
            {
                Action::NoUpdates
            }
            _ => return,
        };
        self.0.push((ts, thread, action));
    }

    pub fn sort(&mut self) {
        self.0.sort_by(|a, b| a.0.total_cmp(&b.0));
    }

    // Restrict matches to the current gap. A blank means missing or ambiguous evidence.
    pub fn columns(&self, renderer: Thread, start: f64, end: f64) -> String {
        let events = &self.0
            [self.0.partition_point(|e| e.0 < start)..self.0.partition_point(|e| e.0 <= end)];
        let mut pairs = events
            .iter()
            .enumerate()
            .filter_map(|(i, (fire, thread, action))| {
                let Action::Fire(frame, id, until) = action else {
                    return None;
                };
                if *thread != renderer || *until < end {
                    return None;
                }
                let mut requests = events[..i].iter().filter(|(_, tid, a)| {
                    *tid == renderer && matches!(a,Action::Request(f,n) if f==frame && n==id)
                });
                let request = requests.next()?.0;
                requests.next().is_none().then_some((request, *fire))
            });
        let Some((request, fire)) = pairs.next().filter(|_| pairs.next().is_none()) else {
            return ",,,,,".into();
        };
        let mut row = format!(
            "{:.3},{:.3},{:.3}",
            (request - start) / 1000.,
            (fire - request) / 1000.,
            (end - fire) / 1000.
        );
        let mut matches = events
            .iter()
            .enumerate()
            .filter_map(|(i, (actual, tid, a))| {
                if tid.0 != renderer.0
                    || !matches!(a, Action::Deadline)
                    || *actual < request
                    || *actual > fire
                {
                    return None;
                }
                let (scheduled, _, Action::Schedule(Some(due))) =
                    events[..i].iter().rev().find(|(_, t, k)| {
                        t == tid
                            && matches!(k, Action::Schedule(_) | Action::Deadline | Action::Begin)
                    })?
                else {
                    return None;
                };
                let begin = events[i + 1..]
                    .iter()
                    .find(|(_, t, k)| t == tid && matches!(k, Action::Begin))?
                    .0;
                if *scheduled > request || *due < request || *due > *actual || begin > fire {
                    return None;
                }
                let no_updates = events[..i]
                    .iter()
                    .rev()
                    .filter(|(_, t, _)| t == tid)
                    .take_while(|(_, _, k)| !matches!(k, Action::Begin | Action::Deadline))
                    .any(|(time, _, k)| *time <= request && matches!(k, Action::NoUpdates));
                Some((*due, *actual, no_updates))
            });
        if let Some((due, actual, no_updates)) = matches.next().filter(|_| matches.next().is_none())
        {
            row.push_str(&format!(
                ",{:.3},{:.3},{}",
                (due - request) / 1000.,
                (actual - due) / 1000.,
                u8::from(no_updates)
            ));
        } else {
            row.push_str(",,,")
        }
        row
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Action::*;

    fn sample() -> Timeline {
        let mut t = Timeline(vec![
            (500., (1, 3), Schedule(Some(17000.))),
            (1000., (1, 3), NoUpdates),
            (3000., (1, 2), Request("page".into(), 7)),
            (18500., (1, 3), Deadline),
            (18800., (1, 3), Begin),
            (18900., (1, 2), Fire("page".into(), 7, 19200.)),
        ]);
        t.sort();
        t
    }

    #[test]
    fn splits_paired_callback_and_late_deadline() {
        let t = sample();
        assert_eq!(
            t.columns((1, 2), 0., 19000.),
            "3.000,15.900,0.100,14.000,1.500,1"
        );
        assert_eq!(t.columns((1, 2), 0., 19300.), ",,,,,");
        assert_eq!(t.columns((2, 2), 0., 19000.), ",,,,,");
    }

    #[test]
    fn invalidated_deadline_and_unrelated_requests() {
        let mut t = sample();
        t.0.push((2100., (1, 3), Schedule(None)));
        t.0.push((2200., (1, 2), Request("other".into(), 7)));
        t.0.push((2300., (1, 2), Request("page".into(), 8)));
        t.sort();
        assert_eq!(t.columns((1, 2), 0., 19000.), "3.000,15.900,0.100,,,");
        t.0.push((2400., (1, 2), Request("page".into(), 7)));
        t.sort();
        assert_eq!(t.columns((1, 2), 0., 19000.), ",,,,,");
    }
}

#[test]
fn reads_chromium_events_out_of_order() {
    let trace: super::Trace=serde_json::from_str(r#"{"traceEvents":[
        {"name":"mono.frame","ph":"I","pid":1,"tid":2,"ts":0},
        {"name":"FireAnimationFrame","ph":"X","pid":1,"tid":2,"ts":18900,"dur":200,"args":{"data":{"frame":"page","id":7}}},
        {"name":"RequestAnimationFrame","ph":"I","pid":1,"tid":2,"ts":3000,"args":{"data":{"frame":"page","id":7}}},
        {"name":"Scheduler::ScheduleBeginImplFrameDeadline","ph":"X","pid":1,"tid":3,"ts":500,"args":{"deadline mode":"BeginImplFrameDeadlineMode::LATE","new deadline":17000}},
        {"name":"Scheduler::OnBeginImplFrameDeadline","ph":"X","pid":1,"tid":3,"ts":18500},
        {"name":"Scheduler::BeginFrame","ph":"X","pid":1,"tid":3,"ts":18800},
        {"name":"mono.frame","ph":"I","pid":1,"tid":2,"ts":19000}
    ]}"#).unwrap();
    assert!(trace
        .samples
        .report(0, 1)
        .unwrap()
        .ends_with(",3.000,15.900,0.100,14.000,1.500,0\n"));
}
