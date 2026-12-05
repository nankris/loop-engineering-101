# Loop engineering: coding-agent workflows compared

This experiment compares coding-agent loops on the same programming tasks using a small local language model.

**Write-up:** Agent loop types head-to-head (not yet published) on [Tech in General](https://nandigamharikrishna.substack.com).

## Question

When the model and tasks are held fixed, do retries, test feedback, planning, tool use, or an evaluator improve coding success enough to justify their extra calls and tokens?

## Setup

The recorded run uses Qwen3-1.7B Q4_K_M served by llama.cpp on CPU, with six threads and two server slots. Sampling used temperature 0.7, top-p 0.8 and top-k 20. The benchmark is the sanitized MBPP test split: the first assertion is visible to the model and success requires all assertions to pass. The final subset contains 30 tasks, one seed and nine arms (270 runs). The arms include a single call, format retry, ReAct tools, test-and-fix, a self-critic, planning, deterministic and model-evaluated goal checks, and a minimal-feedback ablation. Full budgets, settings, task selection and deviations are in [PREREG.md](PREREG.md).

## Results

The following are copied from [results/post_analysis.json](results/post_analysis.json); success means passing all tests, and tokens are mean prompt plus completion tokens per run.

| Arm | Success | Success rate | Mean calls | Mean tokens |
| --- | ---: | ---: | ---: | ---: |
| single | 20/30 | 66.7% | 1 | 265 |
| retry | 21/30 | 70.0% | 1.1 | 320 |
| react | 19/30 | 63.3% | 3.37 | 3168 |
| tdd | 23/30 | 76.7% | 2.07 | 1609 |
| critic | 20/30 | 66.7% | 2.53 | 927 |
| plan | 22/30 | 73.3% | 3.2 | 1662 |
| goal | 20/30 | 66.7% | 4.13 | 4434 |
| goal_llm | 21/30 | 70.0% | 3.67 | 2826 |
| tdd_min | 20/30 | 66.7% | 2.4 | 1697 |

These are descriptive results, not evidence of a reliable ranking. The analysis file includes paired comparisons and confidence intervals.

## Reproduce

From a fresh clone, the analyses require only Python's standard library and run on CPU using the committed raw results. Run them in a copy if you want to preserve the committed analysis files:

```sh
python3 code/analyze.py
python3 code/post_analysis.py
```

The first command writes `results/runs_analysis.json`; the second writes `results/post_analysis.json`. To run the model experiment, install the dependency and start a compatible llama.cpp server with the model obtained separately. No paid API or GPU is required for the recorded CPU configuration; model inference is much slower than analysis. The server and model are external tools and are not included.

```sh
python3 -m pip install -r requirements.txt
export LLM_URL=http://127.0.0.1:8096/v1/chat/completions
python3 code/loops.py --tasks "$(cat results/subset30_task_ids.txt)" --seeds 0 --workers 2 --out results/reproduction.jsonl
```

Configure the server as described in [PREREG.md](PREREG.md), including its model, sampling support and tool-call support. The runner resumes existing output, so choose a new output file for a fresh run. Results and traces from a new run can differ with the server build and hardware. Generated code runs with resource limits but is **not securely isolated**; use an isolated machine or container with no secrets and no network access for inference runs.

## Repository layout

- `code/`: experiment runner, execution helper and analysis scripts.
- `data/`: sanitized benchmark input used by the runner.
- `results/`: raw runs, analyses, pilot and excluded records.
- `traces/`: recorded model interactions.
- `PREREG.md`: protocol, hypotheses and deviations; `LITERATURE.md`: background.

## Licences

The code is MIT licensed; see [LICENSE](LICENSE). The model weights are not redistributed. The sanitized MBPP data is included, along with model-generated code and traces. The exact source revision and licence terms of the included dataset and the specific quantized model file have not been verified against their cards in this offline review; verify both provenance and redistribution rights before treating the repository as ready for further public distribution. Model and dataset rights are separate from the code licence.

## Caveats

The final sample falls below the preregistered minimum, uses a single seed and is underpowered; treat all comparisons as exploratory. The original multi-seed plan was reduced after throughput measurements. Suspended runs were excluded and rerun using the rule recorded in the preregistration. The analysis depends on the recorded tests and outputs, and does not establish general performance on other tasks or models. Model runs require an external server and weights; the execution helper limits resources but is not a security sandbox. Dataset and model provenance and licence terms remain to be verified.
