# Pre-registration: agent loop types head-to-head (written 2026-11-19 ~15:45 IST, before the pilot and any full run)

## Question
On the same coding tasks with the same small local model, how do common agent loop types compare on
success, cost (model calls, tokens), time, and failure modes? Which loop is worth its extra cost?

## Design
- Model: Qwen3-1.7B Q4_K_M, llama.cpp b12230 server on 127.0.0.1:8096 (-t 6, 2 slots, q8_0 KV), non-thinking mode,
  temperature 0.7, top_p 0.8, top_k 20, max 768 tokens per main call (400 for plan/judge, 300 for evaluator). CPU only.
- Tasks: MBPP sanitized, test split (task_id 11-510), fixed random sample (Random(0)), N set after the pilot (target 80, minimum 50).
  Protocol from Austin et al. 2021 / Chen et al. 2023 (Self-Debug): first assert is shown in the prompt ("visible test");
  success = ALL asserts pass (visible + 2 hidden). Reference solutions pass 80/80 in our sandbox.
- Arms (budgets fixed in code/loops.py):
  1. single: one call, no loop.
  2. retry: format-repair only. Re-ask (max 3 attempts) if the reply has no parseable function with the expected name. No test execution.
  3. react: tool loop (run_python, submit). The model decides when it is done. Max 8 model calls.
  4. tdd: verify-and-fix workflow. Harness runs the visible test; on failure feeds the failing assert + actual value back. Max 4 fixes (5 calls).
  5. critic: LLM self-judge (same model, fresh context, cannot run code) returns PASS/FAIL + reason; on FAIL revise. Max 3 judge rounds (<= 5 calls).
  6. plan: plan -> code -> run visible test -> on failure replan + code. Max 2 replans (<= 6 calls).
  7. goal: react tools + external deterministic done-check (visible test) after every submit; if unmet, "goal not met" + feedback, continue. Budget 8 calls.
  8. goal_llm: same as goal, but the done-check is an LLM evaluator reading the transcript (mirrors Claude Code /goal's design). Budget 8 calls incl. evaluator.
  (tdd_min, a harness ablation of feedback quality, belongs to the harness-engineering experiment and is pre-registered there.)
- Seeds: 0, 1, 2 (per-call sampling seed = seed*1000 + call index). Pilot uses seed 99 and is excluded.
- Metrics: success (all asserts), visible-only pass, overfit (visible pass, hidden fail), model calls, prompt+completion tokens,
  wall seconds, stop reason (done / budget), critic false-approve rate (judge PASS on code that fails the tests),
  goal_llm false-done rate (evaluator MET on code that fails the visible test).

## Hypotheses (decision rules)
- H1: tdd > single on success (paired, 95% CI excludes 0).
- H2: critic - single CI includes 0 or is negative (intrinsic self-correction does not help; Huang et al. 2024). A positive CI rejects H2.
- H3: goal (deterministic check) > goal_llm (LLM check) on success, and goal_llm has a false-done rate > 0.
- H4: retry - single is small (|diff| <= 5 pp) because format failures are rare; reported either way.
- H5: among loops with test execution (tdd, plan, goal), tdd is the cheapest (fewest tokens) at a success within 5 pp of the best.
- Exploratory: react vs goal (who decides done: model vs harness); cost-per-solved-task for every arm.

## Statistics
Unit = (task, seed). Paired differences vs single (all arms) and the pre-specified pairs (goal vs goal_llm, tdd vs plan, tdd vs goal, react vs goal).
95% CI by task-cluster bootstrap (resample tasks with replacement, keep all seeds), B = 5000, percentile. Exact McNemar on discordant pairs
as a secondary test; Holm across the 7 "vs single" comparisons. Wilson 95% CI for single-arm rates. No early stopping.
Infrastructure errors (HTTP failures) are re-run, not scored. Every number in the draft is re-derived from results/runs.jsonl by code/analyze.py.

## Budget
CPU only, no paid APIs, finish within ~24 h. N tasks chosen after the pilot from measured throughput (decision recorded in STATUS.md).

## Deviation 1 (logged 2026-11-20 07:00 IST, after 132 of 2,700 full runs; before any analysis of full-run outcomes)
- **Cut:** N reduced from 100 tasks x 3 seeds x 9 arms (2,700 runs) to **30 tasks x 1 seed (seed 0) x 9 arms = 270 runs**.
  Owner decision, made on throughput only (no outcome data looked at).
- **Task choice (deterministic):** the first 30 task_ids of the pre-registered Random(0) sample of 100, in sorted order
  (the order the runner processes them): 12,17,18,19,59,62,68,77,82,83,85,92,93,94,96,97,98,99,102,103,104,106,113,115,116,120,124,126,127,128
  (results/subset30_task_ids.txt). Finished seed-0 runs for these tasks are reused; only missing runs are executed.
- **Suspend-tainted rows:** 8 finished rows had wall times far beyond any real call time (box suspended mid-run; e.g. task 92 goal seed 0 = 35,419 s
  for 8 calls). Rule: a row with wall_seconds / model_calls > 60 s is treated as tainted, moved to results/excluded_suspend_rows.jsonl, and re-run
  (outcome and latency both come from the re-run). Original rows kept in results/runs_full_attempt_backup_20261120.jsonl.
- **Statistical consequences:** unit becomes the task (1 seed), so the bootstrap resamples 30 tasks; CIs are much wider than planned
  (the pre-registered minimum of 50 tasks is not met). All hypotheses are reported as underpowered / exploratory. B stays 5000.
- **Taint rule refined (07:58 IST, before outcome analysis):** "wall/model_calls > 60 s" would also flag genuinely slow long-output runs
  (e.g. task 124 plan: 6 calls, 372 s, CPU busy, no suspend). New rule: wall_seconds / completion_tokens > 2.0 s per generated token.
  Clean rows max 0.71 s/token; the 8 excluded suspend rows are 2.17-42 s/token, so the same 8 rows are caught either way.
