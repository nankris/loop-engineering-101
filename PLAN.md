# Plan and self-critique (2026-11-19 IST)

## Plan
1. LITERATURE.md (done) -> PREREG.md (done, before pilot) -> pilot (6 tasks x 9 arms, seed 99) -> issues-found/ -> fixes -> pilot v2.
2. Size N from pilot throughput (target 80 tasks x 3 seeds x 9 arms = 2,160 runs incl. tdd_min for the harness post).
3. Full runs in the background (resumable), then code/analyze.py -> results/runs_analysis.json -> charts (Excalidraw PNG) -> draft.
4. Stop the llama.cpp server on :8096 when all runs finish.

## Self-critique (threats to validity, stated up front)
- One small model (Qwen3-1.7B, 4-bit). Loop and harness gains are usually largest for weaker models and shrink for frontier models
  (matched-model SWE-bench data). We say this in the post; we do not claim the same sizes for frontier models.
- MBPP tasks are short, single-function problems. Long, multi-file work (where plan/replan or long-running loops shine) is not tested.
  Orchestrator-workers and long-running (Ralph) loops are explained from sources, not measured.
- Arms with a test oracle (tdd, plan, goal) see the visible test result; single/critic/react do not run it unless the model chooses to.
  That asymmetry IS the question ("does a deterministic check pay?"), and hidden asserts guard against overfitting to the visible test.
- Budgets differ by arm by design; we report cost (calls, tokens, time, cost per solved task) next to success.
- Sampling at temperature 0.7: any loop that re-samples gets extra "lottery tickets". The retry arm partly controls for this.
- The critic and the goal_llm evaluator use the same small model as the worker; a stronger judge might do better. Stated as a limitation.
- Wall time is measured with 2 concurrent runs on one CPU server, so absolute seconds include queueing; ratios between arms are the useful number.
- Tool-argument un-escaping (issue 02) is a harness fix we added; it changes react/goal results vs a naive harness. Reported with its fire rate.
