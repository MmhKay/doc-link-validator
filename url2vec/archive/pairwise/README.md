# Archived: the one-pair model (steps 1-2)

Archived on 4 November 2026. This folder holds the first model structure: an NLI cross-encoder that judges one
(link, target) pair at a time. It covers the zero-shot baseline (step 1), fine-tuning of four small models (step 2)
and the scoring of candidate targets as separate pairs (`own` / `margin` / `both`). It was replaced by a model that
compares the link's own target with several candidate targets in one pass (`02_model_finetuning.ipynb`; why in
*Why the model changed* there).

It is kept for two reasons:
- **Baseline.** The saved step-2 model (`models/nli-deberta-v3-xsmall_page_full_repeat`) is the setup the new model
  has to beat, compared on the same validation links.
- **Record.** `02_model_finetuning_pairwise.ipynb` is the notebook of steps 1-2 as it was on 4 November 2026: how
  the evaluation rules were chosen, the step-2 results and the model choice. It was saved without outputs; its
  numbers are in its markdown cells, in `results/{run}/metrics.json` and in `results/summary.csv`. The live notebook
  carries forward the rules that still apply and links back here for the reasons.

Since 1 December 2026 only the baseline run (`nli-deberta-v3-xsmall_page_full_repeat`) keeps its per-link
predictions and bootstrap resamples; the other steps 1-2 runs keep `metrics.json` and `bootstrap.png`. The notebook
cells that compare two of those runs (`train.compare_runs`) or read their `predictions.csv` no longer run.

Nothing new is built on this code. Read it as history: the live code is in `url2vec/` (outside `archive/`).

## What is here

| file | what it is |
|---|---|
| `train.py` | fine-tuning / zero-shot evaluation, metrics, bootstrap, `rebuild_summary`, `compare_runs` |
| `nli.py` | frozen copy of `url2vec/nli.py` as of 4 November 2026 |
| `checker.py` | `MislinkChecker`, `check_site`: scoring links with a trained one-pair model |
| `candidates.py` | frozen copy of `url2vec/candidates.py` with the one-pair scoring (`score` command, `compare`) |
| `show_mislinks.py` | the real val/test mislinks and their fixes as one-pair model inputs (ids V01.., T01..) |
| `configs/` | step configs 1-2 and the job `jobs/xsmall_scored.sh` (the configs of steps 3-4 and `full_grid.yaml` never ran and were removed on 1 December 2026) |
| `02_model_finetuning_pairwise.ipynb` | the notebook of steps 1-2 (run it from the repository root, its first code cell does that) |
| `collect.py`, `preprocess.py`, `negatives.py`, `sites.py` | redirects to the live modules (below) |

## Why it is laid out this way

- **Saved runs stay valid.** A run's fingerprint hashes the contents of `train.py` and `nli.py` (`CODE_FILES`, next
  to `train.py`). Both are byte-identical to the files that trained the saved runs, so their code hash is unchanged
  (`215a27b55026`) and `--config` still skips finished runs. Don't edit these two files: any change, even a comment,
  makes every saved run look stale.
- **`nli.py` is a frozen copy.** `url2vec/mining.py` and `url2vec/preprocess.py` import helpers from the live
  `url2vec/nli.py`, so it stays where it is and may change for the new model. The copy here keeps the one-pair model's
  inputs as they were.
- **The data modules are redirects.** The archived files import `collect`, `preprocess`, `negatives` and `sites`
  relatively (`from . import preprocess`). Each redirect replaces itself with the live module, so the baseline reads
  the same data as the new model.

## Running it

From the repository root:

```bash
python -m url2vec.archive.pairwise.train --config url2vec/archive/pairwise/configs/steps/2_finetune.yaml
python -m url2vec.archive.pairwise.candidates score models/nli-deberta-v3-xsmall_page_full_repeat   # re-score the baseline
python -m url2vec.archive.pairwise.show_mislinks --out mislinks.txt
python -c "from url2vec.archive.pairwise.train import rebuild_summary; rebuild_summary()"
```

`cloud/queue.sh` runs this trainer for `submit <config>` until the new model has its own.
