# Issue group 01: answer extraction picked the wrong code block (pilot, seed 99)

**Found:** pilot run (6 tasks x 9 arms, seed 99, results/pilot.jsonl). `single` failed 3/6 and `plan` 3/6, but the saved "code"
was an assert line, not a function (tasks 19, 68, 77 single; 12, 19, 77 plan).

**Cause:** the model often replies with two code blocks: the function, then a usage example / the test. `extract()` took the
LAST block. `retry` hid the bug because its format check re-asked until a block defined the function.

**Fix (before any full run):** take the last block that contains a `def` line; fall back to the last block. Same parser for every arm.

**Effect on design:** none on arms or budgets. The pilot is excluded from results anyway. Re-piloted after the fix (results/pilot_v2.jsonl).

**Lesson for the post:** a parsing bug in the harness made one-shot look 50 pts worse than it is. Harness plumbing changes results.
