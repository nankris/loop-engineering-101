#!/bin/sh
cd /workspace/experiments/loop-engineering-101/code
python3 loops.py --n 80 --tasks 12,19,62,68,77,82 --seeds 99 --workers 2 --out ../results/pilot_v2.jsonl
cd /workspace/experiments/harness-engineering/code
for v in good vague_desc raw_errors; do python3 tool_ablation.py --variant $v --seeds 99 --tasks h2,h5,h12,h18 --out ../results/pilot.jsonl; done
echo PILOTS_DONE
