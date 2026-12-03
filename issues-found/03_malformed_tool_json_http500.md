# Issue group 03: malformed tool-call JSON -> HTTP 500 -> run silently dropped (pilot v2, both experiments)

**Found:** harness pilot, h18 raw_errors seed 99: "INFRA ERROR ... 500". llama.cpp log: "Failed to parse tool call arguments as JSON ... missing closing quote".

**Cause:** when the model emits a broken tool call, llama.cpp's server refuses the whole response with HTTP 500. The client retried with
the SAME sampling seed, got the same broken output 4 times, and the runner dropped the run. Dropped runs break the paired design
(and would hide a real model failure as an "infrastructure" problem).

**Fix (before any full run):** each retry uses a new seed (seed + 100000 x attempt), in both code/loops.py and the harness
tool_ablation.py (identical for every arm/variant). Resamples are counted (`resamples` per run in the loop experiment).

**Note:** this is itself a harness lesson: how your stack handles a malformed tool call decides whether a run fails, retries, or vanishes from your stats.
