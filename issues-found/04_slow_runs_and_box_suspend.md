# Issue 04: full run far slower than the pilot predicted; box suspends corrupt wall times (full run, 2026-11-19/20)

**Found:** after ~14 h of wall-clock, only 132 of 2,700 runs were finished (planned ETA was ~13 h for all of them).
Log lines like `106 / 2700 92 goal 0 ... 35418.68 s` (8 model calls) and `41 / 2700 59 react 0 ... 10239 s` (2 calls).

**Cause:** the box suspends when no agent is active. In-flight runs are frozen and their `wall_seconds` include the sleep.
Real per-run cost (when awake) matched the pilot (~13-20 s per run with 2 workers), but the machine was asleep most of the night,
so throughput collapsed. 8 of 132 rows had wall_seconds/model_calls > 60 s.

**Fix / handling:**
- Cut to 30 tasks x seed 0 x 9 arms (owner decision; PREREG Deviation 1).
- Tainted rows (wall/call > 60 s) are excluded and re-run; after the run finishes the same check is applied again and any new tainted rows re-run.
- Latency is reported as median (robust) plus mean, and only from rows that pass the check.

**Lesson (harness):** wall-clock time measured on a machine that can sleep is not latency. Log per-call durations or a monotonic
"awake" clock, and sanity-check latency against call counts before you trust it.
