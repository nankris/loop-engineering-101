# Issues found (pilots before full runs)
| # | File | Short | Fixed before full runs? |
|---|------|-------|-------------------------|
| 01 | 01_answer_extraction.md | Parser took the usage-example block instead of the function; made one-shot look 50 pts worse | Yes |
| 02 | 02_tool_argument_escaping_doom_loop.md | Literal "\n" in tool args -> SyntaxError -> model repeated the identical call to the budget | Yes (un-escape, counted) |
| 03 | 03_malformed_tool_json_http500.md | Broken tool-call JSON -> HTTP 500 -> same-seed retries -> run dropped | Yes (new seed per retry) |
Pilot files: results/pilot.jsonl (v1, before fixes), results/pilot_v2.jsonl (after 01-02). Both use seed 99 and are excluded from all results.
| 04 | 04_slow_runs_and_box_suspend.md | Full run 4 days instead of 13 h because the box slept; suspend-inflated wall times; cut to 30 tasks x 1 seed | Handled (Deviation 1) |
