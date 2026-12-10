# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

URL2Vec detects **mislinks** in documentation sites (links whose target exists but is not the page/section the
author meant), framed as NLI: the text around the link is the premise, a description of the target is the
hypothesis. The current model (designed 4 November 2026, built 4 December 2026, `url2vec/comparison.py`) compares a link's own target with rounds of
candidate targets and answers `own` or a candidate (the suggested fix; no `none` answer since 5 November 2026); its
design, decisions and open questions are in `02_model_finetuning.ipynb`. README.md is the high-level report; module
docstrings in `url2vec/` hold the detailed design notes.

## Environment

- Python 3.11 in `.venv`. `torch` is installed separately (not in `requirements.txt`: Colab Enterprise uses its own
  CUDA build).
- `.env` holds secrets (loaded into VS Code terminals); never print or commit it.
- `data/websites/` and `data/repos/` are downloaded upstream sources (gitignored), not project code. Their own
  CLAUDE.md files are excluded in `.claude/settings.local.json`.
- There is no test suite or linter. Check a change by running the affected stage on a small slice (below).
- Running a notebook from the terminal: `nbconvert` is not in `.venv`, so `jupyter nbconvert` is Anaconda's and runs
  Anaconda's Python (broken torch) unless pointed at the `.venv` kernel:
  `JUPYTER_PATH=$PWD/.venv/share/jupyter jupyter nbconvert --to notebook --execute ...`. Cell 49 of 01 needs
  `data/processed_fit` and `data/processed_near` (rebuild, ~3 min each; delete after).

## Pipeline

Each stage is a module CLI run from the repo root, writing files the next stage reads:

```bash
python -m url2vec.collect [site ...]           # data/{site}_links.csv, data/{site}_pages.csv          (~2 min)
python -m url2vec.mining clone [site ...]      # partial clones into data/repos/                         (~2 GB)
python -m url2vec.mining mine  [site ...]      # data/mined/{site}_mined.csv                             (~3.5 h)
python -m url2vec.mining review [site ...]     # re-apply verdicts + manual labels, no git needed        (fast)
python -m url2vec.preprocess                   # data/processed/{train,val,test}*.csv, stats.json        (~30 s)
python -m url2vec.preprocess --pick plausible --page-level --out-dir data/processed_plausible   # comparison model's data (~3 min)
python -m url2vec.candidates build             # data/candidates/retriever_v1/: ranked candidate lists     (~30 min)
python -m url2vec.comparison check             # restarting positions still work (after a transformers upgrade)
python -m url2vec.comparison train --run-name comparison_xsmall   # models/{run}/model.pt, results/{run}/ (L4: configs/jobs/comparison.sh)
python -m url2vec.comparison baseline          # second baseline on the same candidate lists: results/{baseline}/retriever_v1_val.*
python -m url2vec.comparison compare comparison_xsmall            # main comparison on validation (t1/t2 chosen there)
python -m url2vec.comparison lexical           # word-similarity baseline (retriever fit), then: compare comparison_xsmall --baseline lexical_fit
python -m url2vec.comparison test              # the one look at test, thresholds from validation (L4: configs/jobs/comparison_test.sh)
```

Quick check of the trainer: `comparison train --run-name smoke_x --max-train-links 24 --max-eval-links 80
--batch-links 2 --bootstrap 20` (minutes on the M1). The archived one-pair model (the baseline) runs from
`url2vec/archive/pairwise/`:

```bash
python -m url2vec.archive.pairwise.train --config url2vec/archive/pairwise/configs/steps/2_finetune.yaml   # models/{run}/, results/{run}/
python -m url2vec.archive.pairwise.candidates score models/{run}   # validation links vs. candidate targets: results/{run}/candidates_val.*
python -m url2vec.archive.pairwise.show_mislinks [--out FILE]    # real val/test mislinks + fixes as one-pair inputs (V01, T01..)
```

Sites are `kubernetes`, `mdn`, `gitlab`, `docker` (`url2vec/sites.py`: SITES). Faster runs for checking a change:
`mining mine <site> --max-commits N`; `archive.pairwise.train --model <hf-id> --context page --max-train-samples 500
--epochs 0.1 --run-name smoke_<x>`. `--set KEY=VALUE` overrides config values as YAML (`--set max_train_samples=null`,
`--set "models=[a, b]"`).

## Things the code does not make obvious

- **`url2vec/archive/pairwise/` is history, kept runnable as the baseline** (archived 4 November 2026; its
  README.md). Don't build new work on it or copy patterns from it without checking the live code. Its `train.py`
  and `nli.py` are byte-identical to the files that trained the saved runs (code hash `215a27b55026`): never edit
  them, not even a comment. Its `nli.py` is a frozen copy; `url2vec/nli.py` is the live one (`mining.py` and
  `preprocess.py` import from it). Its `collect`/`preprocess`/`negatives`/`sites` modules redirect to the live ones.

- **Train on generated mislinks, evaluate on real ones.** Train = correct links + mislinks generated by
  `negatives.py`. Val/test = correct links + real mined mislinks only. Pages with a real mislink never go to train.
  `val_generated.csv`/`test_generated.csv` are only for per-`context_bin` comparisons, never for training, epoch or
  threshold choice. Keep these split rules intact when editing `preprocess.py`.
- **Choose on validation, report test once.** All comparisons between runs use validation metrics; test is for the
  final chosen setup only.
- **Run reuse is by fingerprint** (archived trainer). `train --config` skips a run when `results/{run}/metrics.json`
  has the same fingerprint: model + hash of every CSV and `stats.json` in `data/processed/` + hash of **only
  `archive/pairwise/train.py` and `archive/pairwise/nli.py`** + settings. Editing `preprocess.py`/`negatives.py`
  invalidates runs only after `preprocess` is re-run, and so does adding any file to `data/processed/`. `--rerun`
  forces retraining.
- **Run names don't include sample sizes or epochs** (`{model}_{context}_{target}[_tokens][_zeroshot][_seedN]`).
  A quick test run without `--run-name` overwrites the real run's `models/` and `results/` folders.
  `url2vec.archive.pairwise.train.rebuild_summary()` regenerates `results/summary.csv` from the `metrics.json` files.
- **`data/mined/real_mislink_review.csv` is a manual review** (verdicts and `mistake_kind` for every mined
  candidate, October 2026). It is hand-made data: don't regenerate or overwrite it. Later reviews go in their own
  file (`real_mislink_review_2026-12-02.csv`, `mining.REVIEW_CSV_UPDATES`), whose labels override it. `mining mine`
  overwrites `{site}_mined.csv`, but the review labels are re-applied from these files (`mining review`, seconds).
- **What counts as a mislink** was widened on 2 December 2026 (01, *What counts as a mislink*): a better page existing
  counts; style/convention/policy changes don't. 128 real mislinks (val 62, test 66), rate 0.1623%. A mistake repeated
  in one fixing commit counts once: the other rows are labelled `mislink_repeat` by hand (never grouped by code); their
  pages still follow the group's split. Verdict checks in `mining.py` use `MISLINK_VERDICTS` exactly, not a prefix.
- **Generator variants live in their own data folder.** `preprocess --pick {fit,near,plausible} --out-dir
  data/processed_{mode}` changes only how wrong targets are picked. The comparison model trains on
  `data/processed_plausible` (decision of 1 December 2026, *A generator without tells* in `01_data_preprocessing.ipynb`;
  since 2 December 2026 it also has the `parent_child` strategy and its own shares, `negatives.PLAUSIBLE_WEIGHTS`;
  since 3 December 2026 it is built with `--page-level`: no #sections, wrong-section mislinks dropped, 116 real
  mislinks (val 57, test 59), rate 0.1472%; 01, *Page level*);
  `data/processed` (random pick) is what steps 1-2 used and must rebuild byte-identically (`--pick random` is not
  written to `stats.json`; new modes must not change the random path). `processed_fit` and `processed_near` are not
  kept: rebuild them (~3 min each) to rerun the realism comparison. All folders have identical val/test files, so runs
  on either are compared with `candidates.compare` (`train.compare_runs` refuses different data hashes). Train on a
  variant with `--data-dir` and a `--run-name` suffix, or it overwrites the default run.
- **Validation predictions per link come from `archive.pairwise.candidates score`** (`own` column of
  `candidates_val.csv`), not from the archived `train.py`, which only saves test predictions.
- **Baselines.** The main comparison (decision of 3 December 2026, 02, *Metrics*) is the new model against the
  **second baseline**, the one-pair xsmall retrained on `data/processed_plausible` (run
  `nli-deberta-v3-xsmall_page_full_plausible`), paired on all validation, both scored on the same candidate lists
  (`data/candidates/retriever_v1/`) at 0.1472%. The saved step-2 model `models/nli-deberta-v3-xsmall_page_full_repeat`
  (trained on `data/processed`, scored on the comparison set `results/{run}/val_seen_in_training.csv` at 0.1623%,
  02, *Baseline*) is the record of steps 1-2; the second baseline against it shows what the generator changed.
  Re-scoring a one-pair model takes about 80 minutes on the M1.
- The archived step configs (`archive/pairwise/configs/steps/1..2`) are the steps that ran; the configs of steps 3-4
  and `full_grid.yaml` never ran and were removed on 1 December 2026. Steps 1-2 runs other than the baseline keep only
  `metrics.json` and `bootstrap.png` (their predictions were removed the same day).
- Mining (~3.5 h) and full laptop training (~10 h per step) are long jobs. Full
  training is meant to run on Colab Enterprise (bundle upload/download steps in `02_model_finetuning.ipynb`,
  *Running on Colab Enterprise*), or queued on a Compute Engine L4 with `cloud/queue.sh` when no L4 is free
  (*Queued runs on Compute Engine*). A queued run bills an L4 from VM creation until its VM is deleted.
- `cloud/startup.sh` runs as the VM's startup script: its output must go to a file, not to stdout (Google's script
  runner breaks the pipe at a line over 64 KB, which froze training once). `queue.sh submit` refuses a bundle
  older than the local files; run `queue.sh bundle` first. `submit <config>` runs the archived trainer until the new
  model has one. `submit` also takes a job script (`configs/jobs/*.sh`, or the archived
  `url2vec/archive/pairwise/configs/jobs/`) for steps of several commands; the VM uploads `models/` to `gs://<bucket>/models/` (`queue.sh models RUN` fetches one).

## Documentation convention

Decisions, reasons and data specifics go in the notebooks, next to the code cells that produce them
(`01_data_preprocessing.ipynb` for data, `02_model_finetuning.ipynb` for the comparison model: design, training and
evaluation). The one-pair model's notebook is archived as `url2vec/archive/pairwise/02_model_finetuning_pairwise.ipynb`
(record of steps 1-2; don't add new work to it). README.md stays a concise high-level report.
