# STATUS (updated 2026-11-20 07:00 IST)
- DEVIATION: full 2,700-run plan stopped at 132 runs (box suspends overnight made it ~4 days). Cut to 30 tasks x seed 0 x 9 arms = 270 runs
  (PREREG Deviation 1; issues-found/04). Finished rows reused; 8 suspend-tainted rows excluded and re-run.
- Subset run started 06:59 IST: code/loops.py --tasks <30 ids> --seeds 0 (nohup, resumable; log results/run_subset30.log, pid results/run_subset30.pid).
  Server :8096 left up. 146 runs to go at ~15-20 s each with 2 workers.

# STATUS (updated 2026-11-19 16:05 IST)
- Done: LITERATURE.md, PREREG.md (before pilot), PLAN.md (incl. self-critique), pilot v1 + v2 (seed 99, excluded), issues-found/ (3 issues, all fixed before full runs).
- Pilot v2 throughput: 54 runs (6 tasks x 9 arms) in 705 s with 2 parallel workers -> ~13 s/run, ~2-2.5 min per task-seed (all 9 arms).
- Decision: N = 100 MBPP tasks x 3 seeds x 9 arms (8 loop arms + tdd_min for the harness post) = 2,700 runs.
- Full runs started 16:03 IST via /workspace/experiments/run_all_full.sh (harness ablation first, ~20 min, then loops). Log: /workspace/experiments/run_all_full.log
- ETA: loops finish ~4-6 AM IST Fri Nov 20 (estimate; harder tasks use more loop calls than the easy pilot tasks).
  The script then runs code/analyze.py and stops the llama.cpp server on :8096 (pid in results/llama_8096.pid). Server on :8084 untouched.
- Next: charts (Excalidraw PNG), re-derive numbers, business-audience draft in /workspace/substack-new-posts/loop-engineering-101/.
