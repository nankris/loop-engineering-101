# Issue group 02: double-escaped newlines in tool arguments caused "doom loops" (pilot, seed 99)

**Found:** `react` task 62 and `goal_llm` task 62 hit the 8-call budget on a trivial task (smallest number in a list);
`goal_llm` tasks 62 and 82 ended with no code at all (one of them was still judged "goal met" by the LLM evaluator).

**Cause (from traces/debug_62_react_99.json):** the model sent `run_python` code with literal `\n` sequences instead of real
newlines (`"def smallest_num(lst):\\n    return min(lst)..."`). Python raised `SyntaxError: unexpected character after line
continuation character`. The model said "Let me fix the code" and re-sent the IDENTICAL call 8 times in a row.

**Fix (before any full run):** the harness un-escapes `\n`, `\t`, `\"` in tool-call code when the code contains no real newline.
Counted per run as `args_unescaped` so we can report how often the fix fired.

**Why this matters for the posts:** a tool-interface quirk, not reasoning, burned the whole budget. Two harness lessons:
normalize tool inputs, and detect repeated identical calls (LangChain's LoopDetectionMiddleware addresses the same pattern).
The un-escape fix applies to every arm that uses tools (react, goal, goal_llm); non-tool arms never see it.
