#!/bin/sh
set -eu
repo_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python3 "$repo_dir/code/loops.py" --n 80 --tasks 12,19,62,68,77,82 --seeds 99 --workers 2 --out "$repo_dir/results/pilot_v2.jsonl"
