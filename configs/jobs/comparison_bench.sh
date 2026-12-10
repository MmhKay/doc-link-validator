#!/bin/bash
# Speed and memory of the comparison model's training steps on the L4, per batch size (url2vec.comparison bench),
# before its full run is planned. About 10 minutes after the VM starts; nothing is kept but the log.
#   cloud/queue.sh bundle && URL2VEC_NAME=comparison-bench cloud/queue.sh submit configs/jobs/comparison_bench.sh
set -euo pipefail
PY=${PY:-.venv/bin/python}
$PY -m url2vec.comparison check
$PY -m url2vec.comparison bench
