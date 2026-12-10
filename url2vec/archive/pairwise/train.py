"""
Fine-tuning and evaluating NLI models as mislink detectors

The model says whether a link is a mislink and, if so, what kind of mistake it is (url2vec.preprocess.TYPE_CLASSES:
'correct', 'near_name', 'namesake', 'copy_paste', 'related_topic', 'wrong_section'; column mismatch_type of the data).
Its output layer (OUTPUTS) has two parts: detection (correct, mislink) and the mismatch type (one output per type).
The loss is the detection loss for every link plus the type loss for mislinks only (gated_loss): the type of a correct
link is not defined, so correct links do not train the type outputs. The mislink score is P(mislink), and the
probability of each class is P(correct) or P(mislink) x P(type | mislink) (class_probs). Pretrained NLI models
already have an entailment/contradiction head, so it is reused instead of replaced (gated_head): 'correct' starts
from 'entailment', 'mislink' and every type from 'contradiction' (or 'not_entailment' for binary NLI models), so the
mislink score starts as the NLI model's contradiction vs. entailment. The zero-shot baseline (--zero-shot) uses the
NLI head as it is: mislink score 1 - P(entailment), no mismatch type. Models without an NLI head get a new head.

Training and evaluation data (url2vec.preprocess): the model is trained on correct links and generated mislinks, and
evaluated (val, test) on correct links and real mislinks only. Mislinks are rare on a real site (real_mislink_rate
in stats.json), much rarer than in the evaluation splits, so evaluation weights the correct links so that
mislinks are that share of the weighted links (--mislink-rate overrides it). Precision and PR-AUC are then the ones
to expect on a real site; recall does not depend on the weights.

Metrics: detection is measured with PR-AUC (average precision, weighted), which suits rare mislinks and does not
depend on a threshold; the mismatch type with log loss. The epoch kept is the one with the best 'selection' score on
the validation set (selection_score): PR-AUC decides, and the type skill (1 - log loss / log(number of mismatch
types)) only breaks ties at 3 decimals of PR-AUC. Threshold: a link is flagged when its score is at least the highest
threshold that still catches --high-recall (0.95) of the validation's real mislinks, if that flags at most
--max-flag-rate (0.1: 100 of 1,000 links, weighted to the real mislink rate); else the highest threshold that
catches --min-recall (0.9). Checking a few extra links is better than missing a mislink, within what a person can
check.

Validation and test: every run is evaluated on the whole validation split (metrics 'validation', columns val.* of
results/summary.csv) and on test. Choices between runs (which model, context, markup) are made on validation;
test is for the final report of the chosen setup, so that it is not tuned on.

Uncertainty: real mislinks are few (about 45 per split), so every metric also gets a 90% interval from a stratified
cluster bootstrap (--bootstrap 1000 resamples; bootstrap_metrics): within each label x site stratum, units are drawn
with replacement, a unit being the repeats of one real mistake or the copies of one correct link (cluster_ids), so
that repeats do not count as independent evidence. The strata and units do not depend on the model and the
resamples only on the seed, so runs with the same seed and data are resampled the same way:
results/{run}/bootstrap.csv keeps the value of every resample, for paired comparisons of two runs (compare_runs),
and results/{run}/bootstrap.png shows their distributions with the 90% and 95% intervals.

Reuse of results: every run records a fingerprint (data files, code, settings); a config skips a run only when
results/{run}/metrics.json has the same fingerprint, otherwise it trains it again (run_config).

Context diagnostic: val_generated.csv and test_generated.csv (url2vec.preprocess) have generated mislinks of the
validation and test pages. They are scored against the same split's correct links only to compare context levels per
context_bin (metrics 'validation_context_diagnostic' and 'context_diagnostic'), which the few real mislinks per bin
cannot do; never for the epoch, the threshold or the main metrics.

With --markup tokens, the parts of the input are labelled with special tokens ([SRC], [ANC], [TGT], ...,
url2vec.nli.SPECIAL_TOKENS) instead of plain sentences. The tokens are added to the tokenizer, and their embeddings
start as the average embedding of a few related words (ex. [ANC] from 'link text start') rather than at random, so
the model can read them from the first training step. They are new to the pretrained model, so there is no
zero-shot baseline with tokens.

The window context level (--context window) is cut with the model's own tokenizer: --window-tokens (default 20)
tokens before and after the anchor (url2vec.nli.add_token_window). Every test link also gets a context_bin by how
many tokens there are around its anchor (none / short / medium / long, see url2vec.nli), and test metrics are
reported per bin, so context levels can be compared on links that have context to give.

Usage:
    python -m url2vec.train --model cross-encoder/nli-deberta-v3-xsmall --context window --window-tokens 20
    python -m url2vec.train --model cross-encoder/nli-deberta-v3-xsmall --context page --markup tokens
    python -m url2vec.train --model cross-encoder/nli-deberta-v3-xsmall --context page --zero-shot
    python -m url2vec.train --config configs/steps/2_finetune.yaml     # every run of one experiment step (README)
    python -m url2vec.train --config configs/steps/3_context.yaml --set models=[cross-encoder/nli-MiniLM2-L6-H768]
    python -m url2vec.train --config configs/steps/2_finetune.yaml --set batch_size=32 --set grad_accum=1 \
        --set max_train_samples=null                                   # CUDA GPU: larger batches, all data

--set KEY=VALUE overrides a config: models/contexts/targets/markups/zero_shot_baseline/wandb_group, or any training
option (batch_size, max_train_samples, seed, report_to, ...). Values are YAML (null, 32, [a, b]).

Mixed precision (bf16 on L4/A100, fp16 on T4) is used automatically on CUDA GPUs; --no-mixed-precision turns it off.

With --report-to wandb, each run is logged to Weights & Biases (project $WANDB_PROJECT, default 'url2vec'; run
`wandb login` once, or set WANDB_API_KEY): training loss and validation metrics while training, then the test
metrics of results/{run}/metrics.json and a table of the real (mined) test examples. Runs of a config are grouped by
the config name (or wandb_group). WANDB_MODE=offline logs to ./wandb for `wandb sync` later.

Outputs:
    models/{run}/                  fine-tuned model + tokenizer (+ url2vec.json with the input format, label mapping
                                   and threshold)
    results/{run}/metrics.json     test metrics (weighted to the real mislink rate) overall and per site / source /
                                   mislink type / real mislink vs. its correction /
                                   context_bin (how much text there is around the link, see url2vec.nli)
    results/{run}/predictions.csv  test predictions (with the window, tokens_before/tokens_after, context_bin, the
                                   probability of every class p_<class> and predicted_type)
    results/{run}/bootstrap.csv    the main validation (val.*) and test metrics on every bootstrap resample
    results/{run}/bootstrap.png    histograms of the bootstrap distributions of the main metrics
    results/summary.csv            one row per run
"""
import argparse
import contextlib
import gc
import glob
import hashlib
import inspect
import json
import math
import os
import shutil
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
import yaml
from datasets import Dataset
from sklearn.metrics import accuracy_score, average_precision_score, log_loss, roc_auc_score
from transformers import (AddedToken, AutoModelForSequenceClassification, AutoTokenizer, DataCollatorWithPadding,
                          Trainer, TrainingArguments, set_seed)

from .nli import (CONTEXT_BINS, CONTEXT_LEVELS, MARKUPS, SPECIAL_TOKENS, TARGET_LEVELS, WINDOW_TOKENS,
                  add_token_window, to_pairs)
from .preprocess import PROCESSED_DIR, TYPE_CLASSES

MODELS_DIR, RESULTS_DIR = './models', './results'
# outputs of a fine-tuned head: detection (correct, mislink), then one output per mismatch type
OUTPUTS = ('correct', 'mislink') + tuple(f'type:{t}' for t in TYPE_CLASSES[1:])
id2label = dict(enumerate(OUTPUTS))
label2id = {t: i for i, t in id2label.items()}
CLASS_IDS = {t: i for i, t in enumerate(TYPE_CLASSES)}     # columns of class_probs
BOOTSTRAP = 1000         # bootstrap resamples of the test set (0: no intervals)
BOOTSTRAP_STRATA = ('label', 'site')
CI_LEVEL = 0.90
# the code a run's results depend on (preprocessing is covered by the data files)
CODE_FILES = [Path(__file__).parent / f for f in ('train.py', 'nli.py')]
# settings of a run that change its results (part of its fingerprint)
# settings that only matter when fine-tuning (not part of a zero-shot run's fingerprint)
TRAINING_KEYS = ('epochs', 'lr', 'batch_size', 'grad_accum', 'max_train_samples', 'max_eval_samples')
SETTING_KEYS = ('context', 'target', 'markup', 'zero_shot', 'epochs', 'lr', 'batch_size', 'grad_accum', 'max_length',
                'max_train_samples', 'max_eval_samples', 'max_test_samples', 'window_tokens', 'min_recall',
                'high_recall', 'max_flag_rate', 'mislink_rate', 'bootstrap', 'seed', 'mixed_precision')
MIN_RECALL = 0.9         # the threshold catches at least this share of the validation's real mislinks ...
HIGH_RECALL = 0.95       # ... or this share, if that still flags at most MAX_FLAG_RATE of the links
MAX_FLAG_RATE = 0.1      # 100 of 1,000 links (weighted to the real mislink rate)


def device_name() -> str:
    if torch.cuda.is_available():
        return 'cuda'
    if torch.backends.mps.is_available():
        return 'mps'
    return 'cpu'


def half_precision():
    """Half-precision type for CUDA GPUs: bfloat16 where supported (L4, A100), else float16 (T4); None elsewhere"""
    if not torch.cuda.is_available():
        return None
    return torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16


def default_run_name(model_name, context, target, zero_shot=False, markup='text', seed=0,
                     window_tokens=WINDOW_TOKENS) -> str:
    if context == 'window' and window_tokens != WINDOW_TOKENS:
        context = f'window{window_tokens}'
    return (f'{model_name.split("/")[-1]}_{context}_{target}' + ('_tokens' if markup == 'tokens' else '')
            + ('_zeroshot' if zero_shot else '') + (f'_seed{seed}' if seed else ''))


def add_markup_tokens(tokenizer, model) -> list:
    """Adds the special tokens of the 'tokens' markup. A new token's embedding starts as the mean embedding of its
    description words (url2vec.nli.SPECIAL_TOKENS): a random vector would look like noise to the pretrained model,
    and with a small learning rate and little data it would take most of the training to become useful.
    Returns the tokens that were new (none for a model that was already fine-tuned with them)."""
    new = [t for t in SPECIAL_TOKENS if t not in tokenizer.get_vocab()]
    if not new:
        return []
    # lstrip: the space before a token is part of it, not a separate token (byte-level BPE tokenizers)
    tokenizer.add_tokens([AddedToken(t, lstrip=True, rstrip=False, special=True, normalized=False) for t in new],
                         special_tokens=True)
    ids = tokenizer.convert_tokens_to_ids(new)
    # some models (DeBERTa-v3) have spare embedding rows; only grow the matrix when needed
    if max(ids) >= model.get_input_embeddings().weight.shape[0]:
        model.resize_token_embeddings(max(ids) + 1, mean_resizing=False)    # rows are set below
    weight = model.get_input_embeddings().weight
    with torch.no_grad():
        for token, i in zip(new, ids):
            words = tokenizer(SPECIAL_TOKENS[token], add_special_tokens=False)['input_ids']
            weight[i] = weight[words].mean(dim=0)
    return new


def is_gated(config) -> bool:
    """True for a head with detection and type outputs (OUTPUTS)"""
    return 'mislink' in {str(v).lower() for v in config.id2label.values()}


def load_model(name, zero_shot=False):
    """Loads a model and maps its outputs: returns (model, pass_id, type_ids). pass_id is the column of a correct link
    in class_probs; type_ids maps every class of TYPE_CLASSES to its column (None for the zero-shot baseline, which only
    says whether a link fits its target)"""
    model = AutoModelForSequenceClassification.from_pretrained(name)
    labels = {str(v).lower(): int(k) for k, v in model.config.id2label.items()}
    if is_gated(model.config):                          # fine-tuned by this script
        return model, CLASS_IDS['correct'], dict(CLASS_IDS)
    entail = next((i for n, i in labels.items() if n.startswith('entail')), None)
    contra = next((i for n, i in labels.items() if n.startswith(('contradict', 'not_entail', 'not entail'))), None)
    if zero_shot:
        if entail is None or contra is None:
            raise ValueError(f'{name} has no NLI head, so it has no zero-shot baseline')
        return model, entail, None
    if entail is not None and contra is not None:
        gated_head(model, entail, contra)
    else:
        model = AutoModelForSequenceClassification.from_pretrained(
            name, num_labels=len(OUTPUTS), id2label=id2label, label2id=label2id, ignore_mismatched_sizes=True)
    return model, CLASS_IDS['correct'], dict(CLASS_IDS)


def gated_head(model, correct_from, mislink_from):
    """Replaces the output layer of an NLI head with OUTPUTS: 'correct' starts as the entailment output, 'mislink' and
    every mismatch type as the contradiction output, so that the mislink score starts as the NLI model's
    contradiction vs. entailment, and the types start equal (they are told apart by fine-tuning)"""
    n = model.config.num_labels
    name = [k for k, m in model.named_modules() if isinstance(m, torch.nn.Linear) and m.out_features == n][-1]
    old = model.get_submodule(name)
    new = torch.nn.Linear(old.in_features, len(OUTPUTS), bias=old.bias is not None,
                          device=old.weight.device, dtype=old.weight.dtype)
    with torch.no_grad():
        for i, out in enumerate(OUTPUTS):
            src = correct_from if out == 'correct' else mislink_from
            new.weight[i] = old.weight[src]
            if old.bias is not None:
                new.bias[i] = old.bias[src]
    parent, _, attr = name.rpartition('.')
    setattr(model.get_submodule(parent) if parent else model, attr, new)
    model.num_labels = len(OUTPUTS)
    model.config.num_labels = len(OUTPUTS)
    model.config.id2label, model.config.label2id = dict(id2label), dict(label2id)
    model.config.problem_type = 'single_label_classification'


def gated_loss(logits, labels):
    """Detection loss (correct vs. mislink) for every link, plus the mismatch type loss for mislinks only (labels are
    TYPE_CLASSES indices, 0 = correct): the type of a correct link is not defined, so its type loss is masked"""
    logits = logits.float()
    mislink = labels > 0
    loss = F.cross_entropy(logits[:, :2], mislink.long(), reduction='none')
    if mislink.any():
        type_loss = torch.zeros_like(loss)
        type_loss[mislink] = F.cross_entropy(logits[mislink][:, 2:], labels[mislink] - 1, reduction='none')
        loss = loss + type_loss
    return loss.mean()


class GatedLossTrainer(Trainer):
    """Trainer with gated_loss"""

    def compute_loss(self, model, inputs, return_outputs=False, **kwargs):
        outputs = model(**{k: v for k, v in inputs.items() if k != 'labels'})
        loss = gated_loss(outputs.logits, inputs['labels'])
        return (loss, outputs) if return_outputs else loss


def softmax(logits) -> np.ndarray:
    return torch.softmax(torch.as_tensor(logits, dtype=torch.float32), dim=-1).numpy()


def class_probs(config, logits) -> np.ndarray:
    """Probabilities from the logits of a model: for a gated head, the classes of TYPE_CLASSES (P(correct), then
    P(mislink) x P(type | mislink) for every type); for any other head, the softmax of its outputs"""
    logits = torch.as_tensor(logits, dtype=torch.float32)
    if not is_gated(config):
        return softmax(logits)
    detect, kinds = torch.softmax(logits[:, :2], dim=-1), torch.softmax(logits[:, 2:], dim=-1)
    return torch.cat([detect[:, :1], detect[:, 1:] * kinds], dim=1).numpy()


def type_probs(probs, type_ids) -> np.ndarray:
    """Probabilities of the classes in TYPE_CLASSES order"""
    return probs[:, [type_ids[t] for t in TYPE_CLASSES]]


def predicted_types(score, threshold, probs) -> list:
    """'correct' below the threshold, else the most likely mismatch type"""
    mismatch = probs[:, 1:].argmax(axis=1) + 1
    return [TYPE_CLASSES[t] if s >= threshold else 'correct' for s, t in zip(score, mismatch)]


def type_metrics(types, probs) -> dict:
    """Log loss of the class (correct or mismatch type) of every link, and of the mismatch type of the mislinks
    (probabilities of the mismatch types renormalised: the type given that the link is a mislink)"""
    y = np.array([TYPE_CLASSES.index(t) for t in types])
    k = len(TYPE_CLASSES)
    out = {'n': int(len(y)), 'log_loss': log_loss(y, probs, labels=list(range(k))) if len(y) else float('nan')}
    mis = y > 0
    if mis.any():
        p = probs[mis][:, 1:]
        p = p / np.clip(p.sum(axis=1, keepdims=True), 1e-12, None)
        true, pred = y[mis] - 1, p.argmax(axis=1)
        out['mislinks'] = int(mis.sum())
        out['log_loss_mislinks'] = log_loss(true, p, labels=list(range(k - 1)))
        out['accuracy_mislinks'] = accuracy_score(true, pred)
        out['confusion_mislinks'] = {TYPE_CLASSES[t + 1]: {TYPE_CLASSES[q + 1]: int(((true == t) & (pred == q)).sum())
                                                          for q in range(k - 1)} for t in range(k - 1) if (true == t).any()}
    return {key: round(float(v), 4) if isinstance(v, float) else v for key, v in out.items()}


def eval_weights(df, rate) -> np.ndarray:
    """Weights that make mislinks `rate` of the weighted links: 1 for a mislink, the same weight for every correct link"""
    return label_weights(df.label.to_numpy(), rate)


def label_weights(y, rate) -> np.ndarray:
    y = np.asarray(y).astype(int)
    pos, neg = int(y.sum()), int((1 - y).sum())
    if not rate or not pos or not neg:
        return np.ones(len(y))
    return np.where(y == 1, 1.0, pos / neg * (1 - rate) / rate)


def binary_metrics(y, score, threshold=0.5, weight=None) -> dict:
    """Recall, precision, share of links flagged, PR-AUC (average precision) and ROC-AUC. With weights (eval_weights),
    precision, flag_rate and PR-AUC are those of a site where mislinks have the real mislink rate"""
    y, score = np.asarray(y).astype(int), np.asarray(score)
    w = np.ones(len(y)) if weight is None else np.asarray(weight, dtype=float)
    pred = (score >= threshold).astype(int)
    out = {'n': int(len(y)), 'mislinks': int(y.sum())}
    if not len(y):
        return out
    flagged = (w * pred).sum()
    out['flag_rate'] = flagged / w.sum()                                  # share of links a person would check
    if y.sum():
        out['recall'] = (pred * y).sum() / y.sum()                        # share of mislinks caught
    if (1 - y).sum():
        out['false_positive_rate'] = (pred * (1 - y)).sum() / (1 - y).sum()
    if y.sum() and (1 - y).sum():
        out.update(precision=(w * pred * y).sum() / flagged if flagged else 0.0,
                   pr_auc=average_precision_score(y, score, sample_weight=w),
                   roc_auc=roc_auc_score(y, score, sample_weight=w))
    return {k: round(float(v), 4) if isinstance(v, (float, np.floating)) else v for k, v in out.items()}


def recall_threshold(y, score, min_recall=MIN_RECALL) -> float:
    """Highest threshold that flags at least min_recall of the mislinks (chosen on the validation set): a missed
    mislink costs more than checking a correct link, so the threshold is set by how many mislinks it must catch"""
    pos = np.sort(np.asarray(score)[np.asarray(y).astype(int) == 1])[::-1]
    if not len(pos):
        return 0.5
    return float(pos[max(int(np.ceil(min_recall * len(pos))) - 1, 0)])


def flag_rate(score, threshold, weight) -> float:
    """Weighted share of links whose score is at least the threshold"""
    weight = np.asarray(weight, dtype=float)
    return float((weight * (np.asarray(score) >= threshold)).sum() / weight.sum())


def choose_threshold(y, score, weight, min_recall=MIN_RECALL, high_recall=HIGH_RECALL, max_flag_rate=MAX_FLAG_RATE):
    """(threshold, recall target) on the validation set: the threshold that catches high_recall of the mislinks if it
    flags at most max_flag_rate of the (weighted) links, else the one that catches min_recall"""
    high = recall_threshold(y, score, high_recall)
    if flag_rate(score, high, weight) <= max_flag_rate:
        return high, high_recall
    return recall_threshold(y, score, min_recall), min_recall


def selection_score(pr_auc, type_log_loss_mislinks) -> float:
    """Score of an epoch on the validation set: PR-AUC decides; the type skill (1 - log loss / log(number of mismatch
    types), 0 for a uniform guess) only breaks ties of PR-AUC rounded to 3 decimals. The skill adds at most 1e-4,
    less than a step of the rounded PR-AUC"""
    skill = 1 - type_log_loss_mislinks / math.log(len(TYPE_CLASSES) - 1)
    skill = 0.0 if not np.isfinite(skill) else min(max(skill, -1.0), 1.0)
    return round(float(pr_auc or 0.0), 3) + (skill + 1) / 2 * 1e-4


def mislink_rate_of(data_dir):
    """Real mislink rate of the data (stats.json of url2vec.preprocess)"""
    try:
        with open(f'{data_dir}/stats.json') as f:
            return json.load(f)['real_mislink_rate']['overall']
    except (FileNotFoundError, KeyError):
        raise SystemExit(f'{data_dir}/stats.json has no real_mislink_rate: run python -m url2vec.preprocess')


def load_split(data_dir, split, max_samples=None, seed=0) -> pd.DataFrame:
    df = pd.read_csv(f'{data_dir}/{split}.csv', keep_default_na=False)
    if 'context' not in df or 'mismatch_type' not in df:
        raise SystemExit(f'{data_dir}/{split}.csv was built by an older version: run python -m url2vec.preprocess')
    if max_samples and len(df) > max_samples:
        # keep every real (mined) example, subsample the rest
        real = df[df.source.isin(['mined', 'mined_fix'])]
        rest = df.drop(real.index).sample(max_samples - min(len(real), max_samples), random_state=seed)
        df = pd.concat([real, rest])
    return df.sample(frac=1, random_state=seed).reset_index(drop=True)


def tokenize(df, tokenizer, context, target, max_length, type_ids, markup='text') -> Dataset:
    """Dataset of (premise, hypothesis, label = output of the link's mismatch_type) that is tokenized batch by batch
    as it is read, to save memory"""
    premises, hypotheses = to_pairs(df, context, target, markup)
    ds = Dataset.from_dict({'premise': premises, 'hypothesis': hypotheses,
                            'label': [type_ids[t] for t in df.mismatch_type]})

    def encode(batch):
        enc = tokenizer(batch['premise'], batch['hypothesis'], truncation=True, max_length=max_length)
        enc['labels'] = batch['label']
        return enc

    ds.set_transform(encode)
    return ds


def free_device_memory():
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    elif torch.backends.mps.is_available():
        torch.mps.empty_cache()


def predict(model, tokenizer, df, context, target, max_length, pass_id, batch_size=32, markup='text') -> np.ndarray:
    """Mislink score of every row of df"""
    return 1 - predict_probs(model, tokenizer, df, context, target, max_length, batch_size, markup)[:, pass_id]


def predict_probs(model, tokenizer, df, context, target, max_length, batch_size=32, markup='text') -> np.ndarray:
    """Probability of every output of the model, for every row of df"""
    device = next(model.parameters()).device
    premises, hypotheses = to_pairs(df, context, target, markup)
    model.eval()
    scores = []
    dtype = half_precision() if device.type == 'cuda' else None
    autocast = torch.autocast('cuda', dtype=dtype) if dtype else contextlib.nullcontext()
    with torch.no_grad(), autocast:
        for i in range(0, len(premises), batch_size):
            batch = tokenizer(premises[i:i + batch_size], hypotheses[i:i + batch_size], truncation=True,
                              max_length=max_length, padding=True, return_tensors='pt').to(device)
            scores.append(class_probs(model.config, model(**batch).logits.float().cpu()))
    free_device_memory()
    return np.concatenate(scores) if scores else np.zeros((0, len(TYPE_CLASSES) if is_gated(model.config) else
                                                           model.config.num_labels))


def cpu_latency_ms(model, tokenizer, df, context, target, max_length, n=50, markup='text') -> float:
    """Average time to check one link on the CPU (batch size 1), as a measure of how light the model is"""
    model = model.to('cpu')
    premises, hypotheses = to_pairs(df.head(n), context, target, markup)
    with torch.no_grad():
        start = time.perf_counter()
        for p, h in zip(premises, hypotheses):
            model(**tokenizer(p, h, truncation=True, max_length=max_length, return_tensors='pt'))
    return round((time.perf_counter() - start) / max(len(premises), 1) * 1000, 2)


def report(df, score, threshold, probs=None, rate=None) -> dict:
    """Test metrics overall, per site, per source, per real mislink verdict and per context_bin, weighted so that
    mislinks have the real mislink rate (eval_weights); real mislinks against their own corrections (real_pairs, not
    weighted: they come in pairs); with probs (class probabilities in TYPE_CLASSES order), the mismatch type (type)"""
    y = df.label.to_numpy()
    w = eval_weights(df, rate)
    groups = lambda col, values: {v: binary_metrics(y[m], score[m], threshold, w[m]) for v in values
                                  for m in [(df[col] == v).to_numpy()] if m.any()}
    out = {'overall': binary_metrics(y, score, threshold, w),
           'by_site': groups('site', df.site.unique()),
           'by_source': groups('source', df.source.unique()),
           'by_neg_type': groups('neg_type', df[df.label == 1].neg_type.unique())}
    pairs = df.source.isin(['mined', 'mined_fix']).to_numpy()
    out['real_pairs'] = binary_metrics(y[pairs], score[pairs], threshold)
    # by how much text there is around the link (url2vec.nli.context_bin): compare context levels within a bin,
    # where the levels give different inputs (ex. window and context only differ for 'long')
    out['by_context'] = groups('context_bin', CONTEXT_BINS)
    if probs is not None:
        out['type'] = type_metrics(df.mismatch_type, probs)
    return out


def cluster_ids(df) -> np.ndarray:
    """Bootstrap unit of every link: the repeats of one real mistake (same anchor, wrong and right target) are one
    unit, and so are the copies of one link (same label, anchor, target and paragraph): repeats are not independent
    evidence. Other links are a unit of their own"""
    anchor = df.anchor.str.lower().str.strip()
    target = df.to_link + '#' + df.to_fragment
    paragraph = df.context.str.lower().str.replace(r'[^a-z0-9]+', ' ', regex=True).str.strip()
    real = df.source.eq('mined').to_numpy()
    keys = np.where(real, ('m|' + anchor + '|' + target + '|' + df.orig_to_link + '#' + df.orig_to_fragment).to_numpy(),
                    ('c|' + df.label.astype(str) + '|' + anchor + '|' + target + '|' + paragraph).to_numpy())
    return pd.factorize(keys)[0]


def stratified_resamples(df, n, seed=0, strata=BOOTSTRAP_STRATA):
    """Row indices of n resamples of df: within each stratum, as many units (cluster_ids) as it has are drawn with
    replacement, and all the rows of a drawn unit are taken"""
    units = cluster_ids(df)
    order = np.argsort(units, kind='stable')
    members = np.split(order, np.searchsorted(units[order], np.arange(1, units.max() + 1)))
    first = np.array([m[0] for m in members])
    keys = df[list(strata)].astype(str).agg('|'.join, axis=1).to_numpy()[first]
    groups = [np.flatnonzero(keys == k) for k in sorted(set(keys))]
    rng = np.random.default_rng(seed)
    for _ in range(n):
        drawn = np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])
        yield np.concatenate([members[u] for u in drawn])


def bootstrap_metrics(df, score, threshold, probs=None, rate=None, n=BOOTSTRAP, seed=0) -> pd.DataFrame:
    """The main metrics on n stratified cluster resamples (one row per resample): detection overall (weighted to the
    real mislink rate), real mislinks vs. their corrections, PR-AUC per context_bin, and with probs the mismatch type
    of the mislinks"""
    y = df.label.to_numpy().astype(int)
    pairs = df.source.isin(['mined', 'mined_fix']).to_numpy()
    bins = df.context_bin.to_numpy() if 'context_bin' in df else None
    types = df.mismatch_type.to_numpy()
    rows = []
    for idx in stratified_resamples(df, n, seed):
        yy, ss = y[idx], score[idx]
        ww = label_weights(yy, rate)
        m = binary_metrics(yy, ss, threshold, ww)
        row = {f'overall.{k}': m.get(k) for k in ('pr_auc', 'roc_auc', 'recall', 'precision', 'flag_rate')}
        p = pairs[idx]
        if p.any():
            row['real_pairs.pr_auc'] = binary_metrics(yy[p], ss[p], threshold).get('pr_auc')
        if bins is not None:
            for b in CONTEXT_BINS:
                mb = bins[idx] == b
                if mb.any():
                    row[f'context_{b}.pr_auc'] = binary_metrics(yy[mb], ss[mb], threshold, ww[mb]).get('pr_auc')
        if probs is not None and (yy == 1).any():
            t = type_metrics(types[idx], probs[idx])
            row['type.log_loss_mislinks'], row['type.accuracy_mislinks'] = t.get('log_loss_mislinks'), t.get('accuracy_mislinks')
        rows.append(row)
    return pd.DataFrame(rows)


BOOTSTRAP_PLOTS = ('overall.pr_auc', 'overall.recall', 'overall.flag_rate', 'type.log_loss_mislinks',
                   'real_pairs.pr_auc')


def plot_bootstrap(samples: pd.DataFrame, path, title=''):
    """Histograms of the bootstrap distributions of the main metrics, validation (val.*) next to test, with the 90%
    (solid) and 95% (dashed) intervals"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    metrics = [m for m in BOOTSTRAP_PLOTS if m in samples or f'val.{m}' in samples]
    if not metrics:
        return
    fig, axes = plt.subplots(len(metrics), 2, figsize=(10, 2.4 * len(metrics)), squeeze=False)
    for row, metric in zip(axes, metrics):
        for ax, column, split in zip(row, (f'val.{metric}', metric), ('validation', 'test')):
            values = samples[column].dropna() if column in samples else pd.Series(dtype=float)
            if values.empty:
                ax.set_axis_off()
                continue
            ax.hist(values, bins=40, color='#4c78a8', alpha=0.8)
            for level, style in ((0.90, '-'), (0.95, '--')):
                for q in ((1 - level) / 2, (1 + level) / 2):
                    ax.axvline(values.quantile(q), color='#e45756', linestyle=style, linewidth=1)
            ax.axvline(values.mean(), color='black', linewidth=1)
            ax.set_title(f'{split}: {metric}', fontsize=9)
            ax.tick_params(labelsize=8)
    fig.suptitle(f'{title} - bootstrap ({len(samples)} resamples; red: 90% solid, 95% dashed; black: mean)', fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def confidence_intervals(samples: pd.DataFrame, level=CI_LEVEL) -> dict:
    """Mean and percentile interval of every column of bootstrap_metrics"""
    low, high = (1 - level) / 2 * 100, (1 + level) / 2 * 100
    return {c: {'mean': round(float(v.mean()), 4), 'ci_low': round(float(np.nanpercentile(v, low)), 4),
                'ci_high': round(float(np.nanpercentile(v, high)), 4)}
            for c, v in samples.astype(float).items() if v.notna().any()}


def compare_runs(run_a, run_b, metric='overall.pr_auc', results_dir=RESULTS_DIR, level=CI_LEVEL) -> dict:
    """Paired bootstrap comparison of two runs (same seed and test data, so the same resamples): the difference
    a - b of a metric, its interval, and the share of resamples where a is better (for a loss, lower is better)"""
    fa, fb = (json.load(open(f'{results_dir}/{r}/metrics.json')).get('fingerprint', {}) for r in (run_a, run_b))
    for key in ('data',):
        if fa.get(key) != fb.get(key):
            raise ValueError(f'{run_a} and {run_b} were evaluated on different {key}: their resamples are not paired')
    sa, sb = fa.get('settings', {}), fb.get('settings', {})
    if (sa.get('seed'), sa.get('bootstrap'), sa.get('max_test_samples')) != (sb.get('seed'), sb.get('bootstrap'), sb.get('max_test_samples')):
        raise ValueError('the runs differ in seed, bootstrap or max_test_samples: their resamples are not paired')
    a = pd.read_csv(f'{results_dir}/{run_a}/bootstrap.csv')[metric]
    b = pd.read_csv(f'{results_dir}/{run_b}/bootstrap.csv')[metric]
    diff = a - b
    better = (diff < 0) if 'loss' in metric else (diff > 0)
    low, high = (1 - level) / 2 * 100, (1 + level) / 2 * 100
    return {'metric': metric, 'difference': round(float(diff.mean()), 4), 'ci_low': round(float(np.nanpercentile(diff, low)), 4),
            'ci_high': round(float(np.nanpercentile(diff, high)), 4), 'a_better_share': round(float(better.mean()), 3)}


def context_diagnostic(model, tokenizer, data_dir, test_df, test_score, pass_id, type_ids, context, target,
                       max_length, markup, threshold, rate, window_tokens, max_samples=None, seed=0, bootstrap=0,
                       split='test'):
    """Generated mislinks of the pages of a split ({split}_generated.csv) against that split's correct links, weighted
    to the real mislink rate: PR-AUC per context_bin, to compare context levels where real mislinks are too few. Not
    used for the epoch, the threshold or the main metrics. None when the file does not exist"""
    path = f'{data_dir}/{split}_generated.csv'
    if not os.path.exists(path):
        return None
    gen = pd.read_csv(path, keep_default_na=False)
    if max_samples and len(gen) > max_samples:
        gen = gen.sample(max_samples, random_state=seed)
    gen = add_token_window(gen, tokenizer, window_tokens)
    out = predict_probs(model, tokenizer, gen, context, target, max_length, markup=markup)
    correct = (test_df.label == 0).to_numpy()
    df = pd.concat([test_df[correct], gen], ignore_index=True)
    score = np.concatenate([test_score[correct], 1 - out[:, pass_id]])
    y, w = df.label.to_numpy(), eval_weights(df, rate)
    result = {'overall': binary_metrics(y, score, threshold, w),
              'by_context': {b: binary_metrics(y[m], score[m], threshold, w[m]) for b in CONTEXT_BINS
                             for m in [(df.context_bin == b).to_numpy()] if m.any()},
              'by_neg_type': {t: binary_metrics(y[m], score[m], threshold) for t in gen.neg_type.unique()
                              for m in [(df.neg_type == t).to_numpy()]}}
    if type_ids:
        result['type'] = type_metrics(gen.mismatch_type, type_probs(out, type_ids))
    if bootstrap:
        samples = bootstrap_metrics(df, score, threshold, None, rate, bootstrap, seed).drop(
            columns=['real_pairs.pr_auc'], errors='ignore')
        result['bootstrap'] = confidence_intervals(samples)
        result['_samples'] = samples.add_prefix('diag.')
    return result


def file_hash(paths) -> str:
    h = hashlib.md5()
    for path in paths:
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 20), b''):
                h.update(chunk)
    return h.hexdigest()[:12]


def run_settings(**kwargs) -> dict:
    """The settings of a run that change its results (SETTING_KEYS), defaults filled in, and the precision of the
    device it would run on"""
    defaults = {k: p.default for k, p in inspect.signature(run).parameters.items() if p.default is not p.empty}
    merged = {**defaults, **kwargs}
    settings = {k: merged.get(k) for k in SETTING_KEYS
                 if not (merged.get('zero_shot') and k in TRAINING_KEYS)}
    dtype = half_precision() if merged.get('mixed_precision', True) else None
    settings['precision'] = str(dtype) if dtype else 'float32'
    return settings


def fingerprint(model_name, data_dir, settings) -> dict:
    """What a run's results depend on: the model, the data files, the code of url2vec and the settings"""
    files = sorted(glob.glob(f'{data_dir}/*.csv')) + [f'{data_dir}/stats.json']
    return {'model': model_name, 'data': file_hash([f for f in files if os.path.exists(f)]),
            'code': file_hash(CODE_FILES), 'settings': settings}


def run(model_name, context='context', target='full', markup='text', data_dir=PROCESSED_DIR, epochs=2, lr=3e-5,
        batch_size=8, grad_accum=2, max_length=256, max_train_samples=None, max_eval_samples=4000,
        max_test_samples=None, window_tokens=WINDOW_TOKENS, min_recall=MIN_RECALL, high_recall=HIGH_RECALL,
        max_flag_rate=MAX_FLAG_RATE, mislink_rate=None, bootstrap=BOOTSTRAP,
        zero_shot=False, seed=0, run_name=None, measure_latency=True, mixed_precision=True,
        report_to='none', wandb_group=None, **_):
    if zero_shot and markup == 'tokens':
        raise ValueError('the pretrained model has not seen the special tokens: use --markup text with --zero-shot')
    set_seed(seed)
    settings = run_settings(context=context, target=target, markup=markup, zero_shot=zero_shot, epochs=epochs, lr=lr,
                            batch_size=batch_size, grad_accum=grad_accum, max_length=max_length,
                            max_train_samples=max_train_samples, max_eval_samples=max_eval_samples,
                            max_test_samples=max_test_samples, window_tokens=window_tokens, min_recall=min_recall,
                            high_recall=high_recall, max_flag_rate=max_flag_rate, mislink_rate=mislink_rate,
                            bootstrap=bootstrap, seed=seed, mixed_precision=mixed_precision)
    run_fingerprint = fingerprint(model_name, data_dir, settings)
    run_name = run_name or default_run_name(model_name, context, target, zero_shot, markup, seed, window_tokens)
    out_model, out_results = f'{MODELS_DIR}/{run_name}', f'{RESULTS_DIR}/{run_name}'
    dtype = half_precision() if mixed_precision else None
    print(f'== {run_name} on {device_name()}' + (f' ({dtype})' if dtype else ''))
    wb_run = None
    if report_to == 'wandb':
        wb_run = start_wandb(run_name, wandb_group, dict(
            model=model_name, context=context, target=target, markup=markup, zero_shot=zero_shot, seed=seed,
            epochs=epochs, lr=lr, batch_size=batch_size, grad_accum=grad_accum, max_length=max_length,
            max_train_samples=max_train_samples, window_tokens=window_tokens, min_recall=min_recall,
            high_recall=high_recall, max_flag_rate=max_flag_rate,
            mislink_rate=mislink_rate or mislink_rate_of(data_dir), device=device_name(),
            precision=str(dtype) if dtype else 'float32'))
    try:
        return _run(model_name, context, target, markup, data_dir, epochs, lr, batch_size, grad_accum, max_length,
                    max_train_samples, max_eval_samples, max_test_samples, window_tokens,
                    (min_recall, high_recall, max_flag_rate), mislink_rate or mislink_rate_of(data_dir), bootstrap,
                    zero_shot, seed, run_name, out_model, out_results, dtype, measure_latency, wb_run, run_fingerprint)
    finally:
        if wb_run is not None:
            wb_run.finish()


def _run(model_name, context, target, markup, data_dir, epochs, lr, batch_size, grad_accum, max_length,
         max_train_samples, max_eval_samples, max_test_samples, window_tokens, recall_rule, rate, bootstrap,
         zero_shot, seed, run_name, out_model, out_results, dtype, measure_latency, wb_run, run_fingerprint):
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model, pass_id, type_ids = load_model(model_name, zero_shot)
    if markup == 'tokens':
        added = add_markup_tokens(tokenizer, model)
        print(f'added {len(added)} special tokens' if added else 'special tokens already in the tokenizer')
    model.to(device_name())
    # the window (and the context_bin) is counted in this model's tokens
    val_df = add_token_window(load_split(data_dir, 'val', max_eval_samples, seed), tokenizer, window_tokens)
    test_df = add_token_window(load_split(data_dir, 'test', max_test_samples, seed), tokenizer, window_tokens)
    train_seconds = 0.0

    if not zero_shot:
        train_df = load_split(data_dir, 'train', max_train_samples, seed)
        if context == 'window':
            train_df = add_token_window(train_df, tokenizer, window_tokens)
        train_ds = tokenize(train_df, tokenizer, context, target, max_length, type_ids, markup)
        val_ds = tokenize(val_df, tokenizer, context, target, max_length, type_ids, markup)
        types_of_output = {i: t for t, i in type_ids.items()}
        val_weights = eval_weights(val_df, rate)       # the validation set is read in order

        config = model.config

        def compute_metrics(eval_pred):
            logits, labels = eval_pred
            probs = class_probs(config, logits)
            score = 1 - probs[:, pass_id]
            out = binary_metrics((labels != pass_id).astype(int), score,
                                 choose_threshold(labels != pass_id, score, val_weights, *recall_rule)[0], val_weights)
            types = type_metrics([types_of_output[l] for l in labels], type_probs(probs, type_ids))
            out['type_log_loss'] = types['log_loss']
            out['type_log_loss_mislinks'] = types.get('log_loss_mislinks', float('nan'))
            out['selection'] = selection_score(out.get('pr_auc', 0.0), out['type_log_loss_mislinks'])
            return out

        args = TrainingArguments(
            output_dir=out_model,
            learning_rate=lr,
            per_device_train_batch_size=batch_size,
            per_device_eval_batch_size=batch_size * 2,
            gradient_accumulation_steps=grad_accum,
            num_train_epochs=epochs,
            weight_decay=0.01,
            warmup_steps=0.06,
            eval_strategy='epoch',
            save_strategy='epoch',
            save_total_limit=1,
            load_best_model_at_end=True,
            # the epoch with the best PR-AUC on the validation set, type skill breaking ties (selection_score)
            metric_for_best_model='selection',
            greater_is_better=True,
            logging_steps=100,
            report_to='wandb' if wb_run is not None else 'none',
            run_name=run_name,
            seed=seed,
            dataloader_pin_memory=False,
            remove_unused_columns=False,    # premise/hypothesis are tokenized on the fly (see tokenize)
            # mixed precision on CUDA GPUs (Colab/cloud): about 2-3x faster, half the memory
            bf16=dtype == torch.bfloat16,
            fp16=dtype == torch.float16,
        )
        trainer = GatedLossTrainer(model=model, args=args, train_dataset=train_ds, eval_dataset=val_ds,
                          processing_class=tokenizer, data_collator=DataCollatorWithPadding(tokenizer),
                          compute_metrics=compute_metrics)
        start = time.perf_counter()
        trainer.train()
        train_seconds = time.perf_counter() - start
        model = trainer.model
        del train_ds, val_ds
        free_device_memory()

    # the whole validation split: the threshold, and the metrics that choices between runs are made on
    full_val = val_df if not max_eval_samples else \
        add_token_window(load_split(data_dir, 'val', None, seed), tokenizer, window_tokens)
    val_out = predict_probs(model, tokenizer, full_val, context, target, max_length, markup=markup)
    val_score = 1 - val_out[:, pass_id]
    val_probs = type_probs(val_out, type_ids) if type_ids else None
    threshold, target_recall = choose_threshold(full_val.label.to_numpy(), val_score, eval_weights(full_val, rate),
                                                *recall_rule)
    test_out = predict_probs(model, tokenizer, test_df, context, target, max_length, markup=markup)
    test_score = 1 - test_out[:, pass_id]
    test_probs = type_probs(test_out, type_ids) if type_ids else None
    metrics = {'run': run_name, 'model': model_name, 'context': context, 'target': target, 'markup': markup,
               'zero_shot': zero_shot, 'seed': seed, 'window_tokens': window_tokens,
               'recall_rule': dict(zip(('min_recall', 'high_recall', 'max_flag_rate'), recall_rule)),
               'target_recall': target_recall,
               'mislink_rate': rate,
               'threshold': round(threshold, 4), 'params_m': round(sum(p.numel() for p in model.parameters()) / 1e6, 1),
               'train_minutes': round(train_seconds / 60, 1), 'train_samples': 0 if zero_shot else len(train_df),
               'fingerprint': run_fingerprint,
               **report(test_df, test_score, threshold, test_probs, rate),
               'validation': report(full_val, val_score, threshold, val_probs, rate)}
    samples = pd.DataFrame()
    if bootstrap:
        val_samples = bootstrap_metrics(full_val, val_score, threshold, val_probs, rate, bootstrap, seed)
        test_samples = bootstrap_metrics(test_df, test_score, threshold, test_probs, rate, bootstrap, seed)
        metrics['bootstrap'] = {'n': bootstrap, 'strata': list(BOOTSTRAP_STRATA), 'unit': 'cluster_ids',
                                'level': CI_LEVEL, 'seed': seed, 'metrics': confidence_intervals(test_samples),
                                'validation': confidence_intervals(val_samples)}
        samples = pd.concat([val_samples.add_prefix('val.'), test_samples], axis=1)
    for split, split_df, split_score, key in (('val', full_val, val_score, 'validation_context_diagnostic'),
                                              ('test', test_df, test_score, 'context_diagnostic')):
        diagnostic = context_diagnostic(model, tokenizer, data_dir, split_df, split_score, pass_id, type_ids, context,
                                        target, max_length, markup, threshold, rate, window_tokens,
                                        max_test_samples if split == 'test' else None, seed, bootstrap, split)
        if diagnostic:
            diag_samples = diagnostic.pop('_samples', None)
            if diag_samples is not None:
                samples = pd.concat([samples, diag_samples.add_prefix('val.' if split == 'val' else '')], axis=1)
            metrics[key] = diagnostic
    if measure_latency:
        metrics['cpu_ms_per_link'] = cpu_latency_ms(model, tokenizer, test_df, context, target, max_length,
                                                    markup=markup)

    if not zero_shot:
        trainer.save_model(out_model)
        for checkpoint in glob.glob(f'{out_model}/checkpoint-*'):
            shutil.rmtree(checkpoint)
        with open(f'{out_model}/url2vec.json', 'w') as f:
            json.dump({'context': context, 'target': target, 'markup': markup, 'max_length': max_length,
                       'window_tokens': window_tokens, 'pass_id': pass_id, 'type_ids': type_ids,
                       'threshold': threshold, 'target_recall': target_recall, 'mislink_rate': rate}, f, indent=2)
    os.makedirs(out_results, exist_ok=True)
    with open(f'{out_results}/metrics.json', 'w') as f:
        json.dump(metrics, f, indent=2)
    predictions = test_df.assign(score=test_score, prediction=(test_score >= threshold).astype(int))
    if test_probs is not None:
        predictions = predictions.assign(**{f'p_{t}': test_probs[:, i] for i, t in enumerate(TYPE_CLASSES)},
                                         predicted_type=predicted_types(test_score, threshold, test_probs))
    predictions.to_csv(f'{out_results}/predictions.csv', index=False)
    if len(samples):
        samples.round(5).to_csv(f'{out_results}/bootstrap.csv', index=False)
        plot_bootstrap(samples, f'{out_results}/bootstrap.png', run_name)
    append_summary(metrics)
    if wb_run is not None:
        log_wandb(wb_run, metrics, predictions, f'{out_results}/bootstrap.png')
    print(json.dumps({'validation': metrics['validation']['overall'], 'test': metrics['overall']}, indent=2))
    return metrics


def summary_row(metrics) -> dict:
    row = {k: metrics.get(k) for k in ('run', 'model', 'context', 'window_tokens', 'target', 'markup', 'zero_shot',
                                       'seed', 'params_m', 'train_samples', 'train_minutes', 'mislink_rate',
                                       'target_recall', 'threshold', 'cpu_ms_per_link')}
    row['markup'] = row['markup'] or 'text'
    row['seed'] = row['seed'] or 0
    for key in ('overall', 'real_pairs'):
        for m in ('pr_auc', 'roc_auc', 'recall', 'precision', 'flag_rate'):
            row[f'{key}.{m}'] = metrics[key].get(m)
    for m in ('log_loss', 'log_loss_mislinks', 'accuracy_mislinks'):
        row[f'type.{m}'] = (metrics.get('type') or {}).get(m)
    for t, m in metrics['by_neg_type'].items():
        row[f'recall.{t}'] = m.get('recall')
    for b, m in metrics.get('by_context', {}).items():
        row[f'context_{b}.n'] = m.get('n')
        row[f'context_{b}.pr_auc'] = m.get('pr_auc')
    diagnostic = metrics.get('context_diagnostic') or {}
    row['diag.pr_auc'] = diagnostic.get('overall', {}).get('pr_auc')
    for b, m in diagnostic.get('by_context', {}).items():
        row[f'diag_context_{b}.n'] = m.get('n')
        row[f'diag_context_{b}.pr_auc'] = m.get('pr_auc')
    # validation: what choices between runs are made on
    val = metrics.get('validation') or {}
    for m in ('pr_auc', 'roc_auc', 'recall', 'precision', 'flag_rate'):
        row[f'val.overall.{m}'] = val.get('overall', {}).get(m)
    row['val.real_pairs.pr_auc'] = val.get('real_pairs', {}).get('pr_auc')
    for m in ('log_loss_mislinks', 'accuracy_mislinks'):
        row[f'val.type.{m}'] = (val.get('type') or {}).get(m)
    for b, m in val.get('by_context', {}).items():
        row[f'val.context_{b}.pr_auc'] = m.get('pr_auc')
    val_diag = metrics.get('validation_context_diagnostic') or {}
    row['val.diag.pr_auc'] = val_diag.get('overall', {}).get('pr_auc')
    for b, m in val_diag.get('by_context', {}).items():
        row[f'val.diag_context_{b}.pr_auc'] = m.get('pr_auc')
    # intervals of the stratified cluster bootstrap (90%)
    rename = lambda k: 'diag_' + k if k.startswith('context_') else 'diag.' + k.split('.', 1)[1]
    boot = metrics.get('bootstrap') or {}
    intervals = {**boot.get('metrics', {}), **{f'val.{k}': v for k, v in boot.get('validation', {}).items()},
                 **{rename(k): v for k, v in diagnostic.get('bootstrap', {}).items()},
                 **{'val.' + rename(k): v for k, v in val_diag.get('bootstrap', {}).items()}}
    for k, v in intervals.items():
        row[f'{k}.ci_low'], row[f'{k}.ci_high'] = v['ci_low'], v['ci_high']
    row['fingerprint.data'] = (metrics.get('fingerprint') or {}).get('data')
    row['fingerprint.code'] = (metrics.get('fingerprint') or {}).get('code')
    return row


def append_summary(metrics):
    row = summary_row(metrics)
    path = f'{RESULTS_DIR}/summary.csv'
    summary = pd.read_csv(path) if os.path.exists(path) else pd.DataFrame()
    summary = summary[summary.run != row['run']] if len(summary) else summary
    pd.concat([summary, pd.DataFrame([row])], ignore_index=True).to_csv(path, index=False)


def rebuild_summary(results_dir=RESULTS_DIR) -> pd.DataFrame:
    """Rebuilds results/summary.csv from every results/{run}/metrics.json (ex. after copying runs from Colab)"""
    rows = []
    for path in sorted(glob.glob(f'{results_dir}/*/metrics.json')):
        with open(path) as f:
            rows.append(summary_row(json.load(f)))
    summary = pd.DataFrame(rows)
    summary.to_csv(f'{results_dir}/summary.csv', index=False)
    return summary


def flatten(d, prefix='') -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out.update(flatten(v, f'{prefix}{k}/'))
        else:
            out[f'{prefix}{k}'] = v
    return out


def start_wandb(run_name, group, config):
    """Starts a W&B run that the Trainer logs into (it reuses an active run) and the test metrics are added to"""
    try:
        import wandb
    except ImportError:
        raise SystemExit('report_to=wandb needs the wandb package: pip install wandb')
    tags = [config['model'].split('/')[-1], config['context'], config['target'], config['markup']]
    tags += ['zero-shot'] if config['zero_shot'] else []
    return wandb.init(project=os.environ.get('WANDB_PROJECT', 'url2vec'), name=run_name, group=group, tags=tags,
                      config=config, job_type='zero-shot' if config['zero_shot'] else 'fine-tune')


def log_wandb(wb_run, metrics, predictions, plot=None):
    """Validation metrics under val/ (what runs are compared on), test metrics under test/, the fingerprint under
    run/, the real mislinks of test as a table and the bootstrap histograms as an image"""
    import wandb
    validation = {'report': metrics.get('validation'), 'context_diagnostic': metrics.get('validation_context_diagnostic'),
                  'bootstrap': (metrics.get('bootstrap') or {}).get('validation')}
    test = {k: v for k, v in metrics.items() if k not in ('run', 'model', 'validation', 'validation_context_diagnostic',
                                                          'fingerprint')}
    if 'bootstrap' in test:
        test['bootstrap'] = {k: v for k, v in test['bootstrap'].items() if k != 'validation'}
    wb_run.summary.update({**flatten(validation, 'val/'), **flatten(test, 'test/'),
                           **flatten(metrics.get('fingerprint') or {}, 'run/fingerprint/')})
    if plot and os.path.exists(plot):
        wb_run.log({'bootstrap': wandb.Image(plot)})
    real = predictions[predictions.source.isin(['mined', 'mined_fix'])]
    cols = ['site', 'source', 'neg_type', 'mismatch_type', 'context_bin', 'anchor', 'context', 'to_link',
            'to_fragment', 'orig_to_link', 'label', 'score', 'prediction', 'predicted_type']
    table = real[[c for c in cols if c in real]]
    wb_run.log({'test/real_examples': wandb.Table(dataframe=table.reset_index(drop=True))})


CONFIG_KEYS = ('models', 'contexts', 'targets', 'markups', 'zero_shot_baseline', 'wandb_group')


def apply_overrides(cfg, overrides) -> dict:
    """--set KEY=VALUE (YAML value): a top-level config key (CONFIG_KEYS) or a training option in 'defaults'"""
    cfg = {**cfg, 'defaults': dict(cfg.get('defaults') or {})}
    for item in overrides or []:
        key, sep, value = item.partition('=')
        if not sep:
            raise SystemExit(f'--set expects KEY=VALUE, got {item!r}')
        key = key.strip().replace('-', '_')
        target = cfg if key in CONFIG_KEYS else cfg['defaults']
        value = yaml.safe_load(value)
        if isinstance(value, str):
            # YAML reads 5e-5 (no dot) as text
            with contextlib.suppress(ValueError):
                value = float(value)
        target[key] = value
    return cfg


def run_config(path, rerun=False, overrides=None):
    """Runs every model x context level x target level x markup in a YAML config (see configs/steps/).
    The zero-shot baseline is run with the text markup only; `markups: []` runs only the baseline.
    Runs that already have results/{run}/metrics.json with the same fingerprint (data, code, settings) are skipped
    unless rerun, so an interrupted grid (ex. a disconnected Colab session) continues where it stopped, and runs
    shared by two steps are trained once; results from other data, code or settings are trained again."""
    with open(path) as f:
        cfg = apply_overrides(yaml.safe_load(f), overrides)
    defaults = cfg['defaults']
    defaults.setdefault('wandb_group', cfg.get('wandb_group') or Path(path).stem)
    for model in cfg['models']:
        for context in cfg.get('contexts', ['context']):
            for target in cfg.get('targets', [defaults.get('target', 'full')]):
                runs = [('text', True)] if cfg.get('zero_shot_baseline', False) else []
                runs += [(markup, False) for markup in cfg.get('markups', ['text'])]
                for markup, zero_shot in runs:
                    name = default_run_name(model, context, target, zero_shot, markup, defaults.get('seed', 0),
                                            defaults.get('window_tokens', WINDOW_TOKENS))
                    options = {**defaults, 'context': context, 'target': target, 'markup': markup,
                               'zero_shot': zero_shot}
                    done = f'{RESULTS_DIR}/{name}/metrics.json'
                    if not rerun and os.path.exists(done):
                        with open(done) as f:
                            old = json.load(f).get('fingerprint') or {}
                        new = fingerprint(model, options.get('data_dir', PROCESSED_DIR), run_settings(
                            **{k: v for k, v in options.items() if k in SETTING_KEYS}))
                        if old == new:
                            print(f'== {name}: done with the same data, code and settings, skipping')
                            continue
                        changed = [k for k in ('model', 'data', 'code') if old.get(k) != new.get(k)] + \
                            [f'settings.{k}' for k in new['settings'] if (old.get('settings') or {}).get(k) != new['settings'][k]]
                        print(f'== {name}: earlier results differ in {", ".join(changed) or "fingerprint"}, running again')
                    run(model, **options)


def main():
    parser = argparse.ArgumentParser(description='Fine-tune and evaluate NLI models for mislink detection.')
    parser.add_argument('--config', help='YAML with models/contexts/targets/defaults; overrides the other options')
    parser.add_argument('--set', dest='overrides', action='append', metavar='KEY=VALUE',
                        help='with --config: override a config key or training option (repeatable)')
    parser.add_argument('--model', default='cross-encoder/nli-deberta-v3-xsmall')
    parser.add_argument('--context', default='context', choices=CONTEXT_LEVELS)
    parser.add_argument('--min-recall', type=float, default=MIN_RECALL,
                        help='the threshold catches at least this share of the validation real mislinks ...')
    parser.add_argument('--high-recall', type=float, default=HIGH_RECALL,
                        help='... or this share, if that flags at most --max-flag-rate of the links')
    parser.add_argument('--max-flag-rate', type=float, default=MAX_FLAG_RATE,
                        help='share of links (weighted to the real mislink rate) the high recall may flag')
    parser.add_argument('--bootstrap', type=int, default=BOOTSTRAP,
                        help='stratified cluster bootstrap resamples for 90%% intervals (0: none)')
    parser.add_argument('--mislink-rate', type=float, default=None,
                        help='share of mislinks the evaluation is weighted to (default: real_mislink_rate in stats.json)')
    parser.add_argument('--window-tokens', type=int, default=WINDOW_TOKENS,
                        help='tokens on each side of the anchor in the window context level (and the context bins)')
    parser.add_argument('--target', default='full', choices=TARGET_LEVELS)
    parser.add_argument('--markup', default='text', choices=MARKUPS,
                        help="label the input parts with plain sentences ('text') or special tokens ('tokens')")
    parser.add_argument('--data-dir', default=PROCESSED_DIR)
    parser.add_argument('--epochs', type=float, default=2)
    parser.add_argument('--lr', type=float, default=3e-5)
    parser.add_argument('--batch-size', type=int, default=8)
    parser.add_argument('--grad-accum', type=int, default=2, help='effective batch size = batch size x grad accum')
    parser.add_argument('--max-length', type=int, default=256)
    parser.add_argument('--max-train-samples', type=int, default=None)
    parser.add_argument('--max-eval-samples', type=int, default=4000, help='validation rows used to choose the epoch during training; the threshold and the validation metrics use the whole split')
    parser.add_argument('--max-test-samples', type=int, default=None)
    parser.add_argument('--zero-shot', action='store_true', help='evaluate the pretrained NLI model without training')
    parser.add_argument('--no-mixed-precision', dest='mixed_precision', action='store_false',
                        help='train in float32 on CUDA GPUs (mixed precision is on by default there)')
    parser.add_argument('--rerun', action='store_true', help='with --config: also redo runs that have results')
    parser.add_argument('--no-latency', dest='measure_latency', action='store_false')
    parser.add_argument('--report-to', default='none', choices=['none', 'wandb'],
                        help='log runs to Weights & Biases (project $WANDB_PROJECT, default url2vec)')
    parser.add_argument('--wandb-group', default=None, help='W&B group of the run (default: the config name)')
    parser.add_argument('--run-name', default=None)
    parser.add_argument('--seed', type=int, default=0)
    args = vars(parser.parse_args())
    config, rerun, overrides = args.pop('config'), args.pop('rerun'), args.pop('overrides')
    if config:
        run_config(config, rerun, overrides)
    elif overrides:
        parser.error('--set needs --config (use the options directly for a single run)')
    else:
        run(args.pop('model'), **args)


if __name__ == '__main__':
    main()
