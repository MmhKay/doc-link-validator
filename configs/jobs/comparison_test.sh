#!/bin/bash
# The one look at test (02_model_finetuning.ipynb, *Order of work* 8): the comparison model, the second baseline and
# the word-similarity baseline scored on test, each with the thresholds (and t1, t2) chosen on validation, unchanged.
# Both models are fetched from the bucket; validation results come back with the bucket's url2vec_results.tar.gz.
#   cloud/queue.sh bundle && URL2VEC_NAME=comparison-test cloud/queue.sh submit configs/jobs/comparison_test.sh
set -euo pipefail
PY=${PY:-.venv/bin/python}
for RUN in comparison_xsmall nli-deberta-v3-xsmall_page_full_plausible; do
  if [ ! -d "models/$RUN" ]; then
    mkdir -p "models/$RUN" && gcloud storage rsync -r "$BUCKET/models/$RUN" "models/$RUN" --quiet
  fi
done
$PY -m url2vec.comparison test
