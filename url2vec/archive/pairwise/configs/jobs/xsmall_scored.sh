#!/bin/bash
# Train nli-deberta-v3-xsmall with the step-2 settings on one dataset, then score its validation links against
# candidate targets (02_model_finetuning.ipynb, *Two ideas against false alarms*). The model is kept (startup.sh
# uploads models/).
#   cloud/queue.sh bundle && cloud/queue.sh submit url2vec/archive/pairwise/configs/jobs/xsmall_scored.sh [DATA_DIR RUN_NAME]
# default: data/processed, nli-deberta-v3-xsmall_page_full_repeat (the step-2 run again, with its model kept; same
# data, code and settings, so it also shows how much a repeat run varies). For a generator variant, ex.:
#   URL2VEC_NAME=xsmall-fitgen2 cloud/queue.sh submit url2vec/archive/pairwise/configs/jobs/xsmall_scored.sh data/processed_fit2 nli-deberta-v3-xsmall_page_full_fitgen2
set -euo pipefail
PY=${PY:-.venv/bin/python}
DATA=${1:-data/processed}
RUN=${2:-nli-deberta-v3-xsmall_page_full_repeat}
# the settings of step 2 on an L4 (url2vec/archive/pairwise/configs/steps/2_finetune.yaml with cloud/queue.sh GPU_ARGS)
COMMON=(--model cross-encoder/nli-deberta-v3-xsmall --context page --target full --markup text --epochs 2 --lr 3e-5
        --batch-size 32 --grad-accum 1 --max-length 256 --max-eval-samples 4000 --window-tokens 20 --seed 0)

# a model already in the bucket (an earlier job that stopped after training) is reused, not trained again; its
# results/ came back with the bucket's url2vec_results.tar.gz
if [ -n "${BUCKET:-}" ] && gcloud storage ls "$BUCKET/models/$RUN/url2vec.json" >/dev/null 2>&1 \
    && [ -f "results/$RUN/metrics.json" ]; then
  echo "== $RUN: trained earlier, downloading the model"
  mkdir -p "models/$RUN" && gcloud storage rsync -r "$BUCKET/models/$RUN" "models/$RUN" --quiet
else
  $PY -m url2vec.archive.pairwise.train "${COMMON[@]}" --data-dir "$DATA" --run-name "$RUN"
fi
$PY -m url2vec.archive.pairwise.candidates score "models/$RUN" --data-dir "$DATA"
