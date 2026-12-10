"""
Candidate targets of a link

Instead of asking "does this link look wrong?", a checker can ask "is there a target nearby that fits better?": score
the link's own target and a few candidate targets with the same model, and flag the link when a candidate wins. The
candidates come from the same relations as the generated mislinks (url2vec/negatives.py), seen from the link's
current target, plus searches by the anchor text:

    anchor_title         pages whose title is spelled most like the anchor (character n-grams)
    anchor_context_text  pages whose title + summary best match the anchor + context (word TF-IDF)
    near_name            pages whose title is spelled most like the current target's title
    similar              pages whose title + summary are most like the current target's
    sibling              pages next to the current target in the site tree, most like the anchor first
    namesake             pages with the current target's last path segment in another folder (all of them)
    page_links           the other targets linked from the same page (all of them)
    same_anchor          targets that other pages link with the same anchor text (all of them)
    sections             the other sections of the current target (for a wrong #fragment)

The first five are ranked and cut to the top k; the others are kept whole. coverage() measures, for real mislinks,
how often the fix is among the candidates: a mislink whose fix is not a candidate can never be caught this way.

    finder = CandidateFinder(pages_df, links_df, k=3)
    finder.sources(link)       # {source: [paths]}, link = dict/row with anchor, context, from_link, to_link

Scoring with a trained model (score_split, or the command line below) scores every link of a split with its own
target and with each candidate, and compares three ways of flagging a link on the same links and resamples:

    own     1 - P(correct | own target): the model judging the link alone (the per-link validation predictions)
    margin  max P(correct | candidate) - P(correct | own target): a candidate fits better than the own target
    both    (1 - P(correct | own target)) x max P(correct | candidate): the own target looks wrong and a candidate
            looks right

Each gets its threshold by the same recall rule as training (url2vec.archive.pairwise.train.choose_threshold) and the same metrics,
weighting and bootstrap as the run's validation metrics, plus the paired difference with `own` and, for the real
mislinks caught, how often the best candidate is the fix (the suggestion a reviewer would see). Validation only:
test stays for the final setup.

    python -m url2vec.archive.pairwise.candidates score models/<run> [--data-dir data/processed] [--k 1] [--max-sections 5]
    # -> results/<run>/candidates_val.csv (one row per link) and candidates_val.json (metrics)

compare((run_a, score_a), (run_b, score_b)) gives the paired difference of two scored setups, also for runs trained
on different data folders (ex. data/processed and data/processed_fit): url2vec.archive.pairwise.train.compare_runs refuses those, but
their validation links are the same, so the resamples are too (compare checks the links match).
"""
import argparse
import json
import os
import posixpath
import time
from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from . import negatives, preprocess
from .sites import DATA_DIR, links_csv

REVIEW_CSV = f'{DATA_DIR}/mined/real_mislink_review.csv'
RANKED = ('anchor_title', 'anchor_context_text', 'near_name', 'similar', 'sibling')
SCORES = ('own', 'margin', 'both')
UNRANKED = ('namesake', 'page_links', 'same_anchor')


def drop_fixes(links: pd.DataFrame, review: pd.DataFrame) -> pd.DataFrame:
    """Links without the reviewed fixes (data/mined/real_mislink_review.csv): today's site already contains them, so
    they would point a checker to the answer for the very mistakes it is evaluated on"""
    fixes = set(zip(review.from_link, review.anchor.str.lower(), review.new_to_link))
    keep = [k not in fixes for k in zip(links.from_link, links.anchor.str.lower(), links.to_link)]
    return links[keep]


class CandidateFinder:
    """Candidate targets for the links of one site, from its pages (data/{site}_pages.csv) and links"""

    def __init__(self, pages: pd.DataFrame, links: pd.DataFrame, k=3):
        self.k = k
        self.site = negatives.SitePages(pages, links)
        info = self.site.pages
        self.paths = self.site.paths
        self._chars = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4)).fit(info.title)
        self._titles = self._chars.transform(info.title)
        text = (info.title + '. ' + info.summary).to_numpy()
        self._words = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words='english').fit(text)
        self._texts = self._words.transform(text)
        self.page_links = defaultdict(set)
        self.anchor_links = defaultdict(set)
        for f, a, t in zip(links.from_link, links.anchor.str.lower(), links.to_link):
            self.page_links[f].add((a, t))
            self.anchor_links[a].add((f, t))

    def _top(self, scores, paths=None):
        paths = self.paths if paths is None else paths
        return [paths[i] for i in np.argsort(-scores)[:self.k]]

    def sources(self, link) -> dict:
        """{source: candidate paths} for one link (its own target excluded; its own page is kept: 2 of the 43 real
        validation mislinks were fixed by pointing them to the page they are on)"""
        get = link.get if isinstance(link, dict) else lambda c, d='': getattr(link, c, d)
        anchor, target, page = get('anchor', ''), get('to_link', ''), get('from_link', '')
        a = anchor.lower()
        out = {'anchor_title': self._top(linear_kernel(self._chars.transform([anchor]), self._titles)[0]),
               'anchor_context_text': self._top(linear_kernel(
                   self._words.transform([anchor + ' ' + get('context', '')]), self._texts)[0]),
               'near_name': self.site.near_names(target)[:self.k],
               'similar': self.site.similar(target)[:self.k],
               'namesake': self.site.namesakes(target)}
        sib = self.site.siblings(target)
        rows = [self.site._row[p] for p in sib]
        out['sibling'] = self._top(linear_kernel(self._chars.transform([anchor]), self._titles[rows])[0], sib) if sib else []
        # the same link (same anchor and target) is not evidence for itself
        out['page_links'] = sorted({t for aa, t in self.page_links.get(page, ()) if aa != a})
        out['same_anchor'] = sorted({t for f, t in self.anchor_links.get(a, ()) if f != page})
        return {s: [p for p in v if p != target] for s, v in out.items()}

    def candidates(self, link) -> set:
        return set().union(*map(set, self.sources(link).values()))

    def sections(self, link) -> list:
        get = link.get if isinstance(link, dict) else lambda c, d='': getattr(link, c, d)
        return [f for f, _ in self.site.fragments.get(get('to_link', ''), []) if f != get('to_fragment', '')]

    def top_sections(self, link, n) -> list:
        """The n other sections of the link's target whose heading is spelled most like the anchor and the text
        around it (only for a link with a #fragment: one without may be meant for the whole page). With the context,
        the right section ranks first for all 4 wrong sections among the real validation mislinks; with the anchor
        alone, one ranks 8th ('see Gotchas' for the section 'Avoid using expect_any_instance_of ...')"""
        if not link.to_fragment:
            return []
        frags = self.sections(link)
        if len(frags) <= n:
            return frags
        scores = self.site.section_fit(link, link.to_link, frags, with_context=True)
        return [frags[i] for i in np.argsort(-scores, kind='stable')[:n]]


def coverage(mislinks: pd.DataFrame, finder: CandidateFinder) -> pd.DataFrame:
    """For each real mislink (label 1, fix in orig_to_link/orig_to_fragment): whether its fix is a candidate, which
    sources find it, and how many candidates there are. A wrong section counts as found when the right #fragment is
    one of the sections of the page"""
    rows = []
    for r in mislinks.itertuples(index=False):
        src = finder.sources(r)
        same_page = r.to_link == r.orig_to_link
        by = ['sections'] if same_page and r.orig_to_fragment in finder.sections(r) else \
            [] if same_page else [s for s, v in src.items() if r.orig_to_link in v]
        rows.append({'site': r.site, 'mismatch_type': r.mismatch_type, 'anchor': r.anchor, 'to_link': r.to_link,
                     'fix': r.orig_to_link, 'found': bool(by), 'found_by': ', '.join(by),
                     'fix_on_site': r.orig_to_link in finder.site._row,
                     'n_candidates': len(set().union(*map(set, src.values())))})
    return pd.DataFrame(rows)


def candidate_counts(links: pd.DataFrame, finder: CandidateFinder) -> pd.DataFrame:
    """Number of candidates (and of sections of the target) per link: the extra model calls a check would cost"""
    return pd.DataFrame([{'n_candidates': len(finder.candidates(r)), 'n_sections': len(finder.sections(r))}
                         for r in links.itertuples(index=False)])


def with_targets(rows: pd.DataFrame, targets, pages: pd.DataFrame) -> pd.DataFrame:
    """The links of rows pointed to other targets [(to_link, to_fragment)], with the targets' title, summary and
    section (the rest of each link, its anchor, context and source page, is unchanged)"""
    titles, summaries = dict(zip(pages.path, pages.title)), dict(zip(pages.path, pages.summary))
    sections = {p: dict(json.loads(f)) for p, f in zip(pages.path, pages.fragments)}
    out = rows.copy()
    out['to_link'] = [t for t, _ in targets]
    out['to_fragment'] = [f for _, f in targets]
    out['to_title'] = out.to_link.map(titles).fillna('')
    out['to_summary'] = out.to_link.map(summaries).fillna('')
    out['to_section'] = [sections.get(t, {}).get(f, '') if f else '' for t, f in targets]
    return out


def candidate_pairs(df: pd.DataFrame, k=1, max_sections=5, review=None) -> pd.DataFrame:
    """One row per (link, candidate target) for the links of df: the link with the candidate as its target, and
    `link` = the index of the link in df. The reviewed fixes are dropped from the site's links first (drop_fixes)"""
    review = pd.read_csv(REVIEW_CSV, keep_default_na=False) if review is None else review
    parts = []
    for site, d in df.groupby('site'):
        pages = preprocess.load_pages(site)
        links = drop_fixes(pd.read_csv(links_csv(site), keep_default_na=False), review)
        finder = CandidateFinder(pages, links, k)
        idx, targets = [], []
        for i, r in zip(d.index, d.itertuples(index=False)):
            for p in sorted(finder.candidates(r)):
                idx.append(i)
                targets.append((p, ''))
            for f in finder.top_sections(r, max_sections):
                idx.append(i)
                targets.append((r.to_link, f))
        if idx:
            parts.append(with_targets(df.loc[idx], targets, pages).assign(link=idx))
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def link_scores(df: pd.DataFrame, own_p_correct, pairs: pd.DataFrame, pair_p_correct) -> pd.DataFrame:
    """Per link: own score, best candidate, and the SCORES (see the module docstring)"""
    out = df[['site', 'label', 'source', 'mismatch_type', 'from_link', 'anchor', 'context', 'to_link', 'to_fragment',
              'orig_to_link', 'orig_to_fragment']].copy()
    out['p_correct'] = own_p_correct
    out['n_candidates'] = 0
    out['best_candidate'], out['best_fragment'], out['best_p_correct'] = '', '', 0.0
    if len(pairs):
        p = pairs[['link', 'to_link', 'to_fragment']].assign(p=pair_p_correct)
        best = p.loc[p.groupby('link').p.idxmax()].set_index('link')
        out.loc[best.index, 'best_candidate'] = best.to_link
        out.loc[best.index, 'best_fragment'] = best.to_fragment
        out.loc[best.index, 'best_p_correct'] = best.p
        out.loc[best.index, 'n_candidates'] = p.groupby('link').size()
    out['own'] = 1 - out.p_correct
    out['margin'] = out.best_p_correct - out.p_correct
    out['both'] = out.own * out.best_p_correct
    out['fix_suggested'] = (out.label == 1) & (out.best_candidate == out.orig_to_link) & \
        ((out.best_fragment == out.orig_to_fragment) | (out.to_link != out.orig_to_link))
    return out


def evaluate(df: pd.DataFrame, scored: pd.DataFrame, rate, bootstrap=1000, seed=0, recall_rule=None) -> dict:
    """Metrics of every score in SCORES on the links of df (rows of scored in the same order): threshold by the
    training recall rule, weighted metrics, real mislinks vs. their fixes, 90% intervals and the paired difference
    with `own` from the same stratified cluster resamples, and how often the best candidate of a caught real
    mislink is its fix"""
    from .train import (CI_LEVEL, binary_metrics, bootstrap_metrics, choose_threshold, confidence_intervals,
                        eval_weights)
    y, w = df.label.to_numpy().astype(int), eval_weights(df, rate)
    pairs = df.source.isin(['mined', 'mined_fix']).to_numpy()
    out, samples = {}, {}
    for name in SCORES:
        score = scored[name].to_numpy()
        threshold, target_recall = choose_threshold(y, score, w, *(recall_rule or ()))
        caught = (score >= threshold) & (y == 1) & (df.source == 'mined').to_numpy()
        out[name] = {'threshold': round(float(threshold), 4), 'target_recall': target_recall,
                     'overall': binary_metrics(y, score, threshold, w),
                     'real_pairs': binary_metrics(y[pairs], score[pairs], threshold),
                     'fix_suggested': int(scored.fix_suggested.to_numpy()[caught].sum()), 'real_caught': int(caught.sum())}
        if bootstrap:
            samples[name] = bootstrap_metrics(df, score, threshold, rate=rate, n=bootstrap, seed=seed)
            out[name]['intervals'] = confidence_intervals(samples[name])
    if bootstrap:
        low, high = (1 - CI_LEVEL) / 2 * 100, (1 + CI_LEVEL) / 2 * 100
        for name in SCORES[1:]:
            out[name]['vs_own'] = {}
            for metric in ('overall.pr_auc', 'overall.flag_rate', 'overall.precision'):
                diff = samples[name][metric] - samples['own'][metric]
                out[name]['vs_own'][metric] = {'difference': round(float(diff.mean()), 4),
                                               'ci_low': round(float(np.nanpercentile(diff, low)), 4),
                                               'ci_high': round(float(np.nanpercentile(diff, high)), 4)}
    return out


def score_split(model_dir, data_dir=preprocess.PROCESSED_DIR, split='val', k=1, max_sections=5, max_links=None,
                bootstrap=1000, seed=0, results_dir='./results'):
    """Scores the links of a split with their own target and their candidates (see the module docstring); writes
    results/<run>/candidates_<split>.csv and .json. max_links (for a quick check): keep the real mislinks and their
    fixes, and a sample of the other links"""
    import torch
    from .checker import MislinkChecker
    from .train import load_split, mislink_rate_of
    run = os.path.basename(os.path.normpath(model_dir))
    df = load_split(data_dir, split, max_links, seed)    # same rows and order as the run's validation metrics
    start = time.perf_counter()
    pairs = candidate_pairs(df, k, max_sections)
    print(f'== {run}: {len(df)} links, {len(pairs)} candidate pairs ({time.perf_counter() - start:.0f} s)')
    checker = MislinkChecker(model_dir)
    with torch.no_grad():
        start = time.perf_counter()
        own = checker.probs(df.to_dict('records'))[:, 0]
        cand = checker.probs(pairs.drop(columns='link').to_dict('records'))[:, 0] if len(pairs) else np.zeros(0)
    seconds = time.perf_counter() - start
    print(f'scored {len(df) + len(pairs)} pairs in {seconds:.0f} s')
    scored = link_scores(df, own, pairs, cand)
    rate = checker.cfg.get('mislink_rate') or mislink_rate_of(data_dir)
    metrics = {'run': run, 'split': split, 'data_dir': data_dir, 'k': k, 'max_sections': max_sections,
               'links': len(df), 'pairs': int(len(pairs)), 'score_seconds': round(seconds, 1),
               'candidates_per_link': {'median': float(scored.n_candidates.median()),
                                       'p90': float(scored.n_candidates.quantile(0.9))},
               **evaluate(df, scored, rate, bootstrap, seed)}
    out = f'{results_dir}/{run}'
    os.makedirs(out, exist_ok=True)
    scored.to_csv(f'{out}/candidates_{split}.csv', index=False)
    with open(f'{out}/candidates_{split}.json', 'w') as f:
        json.dump(metrics, f, indent=2)
    print(json.dumps({n: {'flag_rate': metrics[n]['overall'].get('flag_rate'), 'pr_auc': metrics[n]['overall'].get('pr_auc'),
                          'fix_suggested': f"{metrics[n]['fix_suggested']}/{metrics[n]['real_caught']}"}
                      for n in SCORES}, indent=2))
    return metrics


def compare(a, b, metrics=('overall.pr_auc', 'overall.flag_rate', 'overall.precision'), split='val',
            results_dir='./results', n=1000, seed=0) -> pd.DataFrame:
    """Paired bootstrap difference a - b of two scored setups, a and b = (run, score in SCORES), from their
    candidates_<split>.csv; each keeps its own threshold (candidates_<split>.json)"""
    from .train import CI_LEVEL, bootstrap_metrics, mislink_rate_of
    frames, thresholds = [], []
    for run, score in (a, b):
        frames.append(pd.read_csv(f'{results_dir}/{run}/candidates_{split}.csv', keep_default_na=False))
        with open(f'{results_dir}/{run}/candidates_{split}.json') as f:
            info = json.load(f)
        thresholds.append(info[score]['threshold'])
    key = ['site', 'label', 'from_link', 'anchor', 'to_link', 'to_fragment']
    if not frames[0][key].astype(str).equals(frames[1][key].astype(str)):
        raise ValueError(f'{a[0]} and {b[0]} were scored on different links: their resamples are not paired')
    rate = mislink_rate_of(info['data_dir'])
    samples = [bootstrap_metrics(df, df[score].to_numpy(), t, rate=rate, n=n, seed=seed)
               for df, (_, score), t in zip(frames, (a, b), thresholds)]
    low, high = (1 - CI_LEVEL) / 2 * 100, (1 + CI_LEVEL) / 2 * 100
    rows = []
    for m in metrics:
        diff = samples[0][m] - samples[1][m]
        rows.append({'metric': m, 'a': round(float(samples[0][m].mean()), 4), 'b': round(float(samples[1][m].mean()), 4),
                     'difference': round(float(diff.mean()), 4), 'ci_low': round(float(np.nanpercentile(diff, low)), 4),
                     'ci_high': round(float(np.nanpercentile(diff, high)), 4)})
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description='Score links against candidate targets with a trained model.')
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('score', help='score a split: results/<run>/candidates_<split>.csv/.json')
    p.add_argument('model_dir')
    p.add_argument('--data-dir', default=preprocess.PROCESSED_DIR)
    p.add_argument('--split', default='val', choices=['val', 'test'])
    p.add_argument('--k', type=int, default=1, help='candidates kept from each ranked source')
    p.add_argument('--max-sections', type=int, default=5, help='other sections of the target, for links with a #fragment')
    p.add_argument('--max-links', type=int, default=None, help='quick check: real mislinks and fixes + a sample')
    p.add_argument('--bootstrap', type=int, default=1000)
    args = vars(parser.parse_args())
    args.pop('command')
    score_split(args.pop('model_dir'), **args)


if __name__ == '__main__':
    main()
