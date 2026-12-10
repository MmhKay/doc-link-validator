#!/bin/bash
# The comparison model's full run on an L4 (02_model_finetuning.ipynb, *Order of work* 6-7), as one job (an L4 can
# take hours to come free):
#   0. bench: speed and memory per batch on this GPU, for the record (~10 min; a failure doesn't stop the job)
#   1. the second baseline (archived checkpoint, fetched from the bucket) on the same candidate lists
#   2. training (2 epochs; the epoch with the best validation PR-AUC, every candidate checked, is kept); if it fails
#      (out of memory), again with checkpointing
#   3. the main comparison on validation (t1 and t2 chosen there). Test is not scored.
#   cloud/queue.sh bundle && URL2VEC_NAME=comparison cloud/queue.sh submit configs/jobs/comparison.sh [BATCH_LINKS GRAD_ACCUM]
set -euo pipefail
PY=${PY:-.venv/bin/python}
RUN=comparison_xsmall
BASELINE=nli-deberta-v3-xsmall_page_full_plausible
BATCH=${1:-16}
ACCUM=${2:-2}

$PY -m url2vec.comparison check
$PY -m url2vec.comparison bench "$BATCH" "$BATCH:checkpointing" || echo "== bench failed, going on"

if [ ! -f "results/$BASELINE/retriever_v1_val.json" ]; then
  if [ ! -f "models/$BASELINE/url2vec.json" ]; then
    mkdir -p "models/$BASELINE" && gcloud storage rsync -r "$BUCKET/models/$BASELINE" "models/$BASELINE" --quiet
  fi
  $PY -m url2vec.comparison baseline "models/$BASELINE"
fi

if ! $PY -m url2vec.comparison train --run-name "$RUN" --batch-links "$BATCH" --grad-accum "$ACCUM"; then
  echo "== training failed, again with checkpointing"
  $PY -m url2vec.comparison train --run-name "$RUN" --batch-links "$BATCH" --grad-accum "$ACCUM" --checkpointing
fi
$PY -m url2vec.comparison compare "$RUN"
