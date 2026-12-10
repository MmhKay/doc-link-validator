"""
Preprocessing: turn scraped links (+ mined real mislinks) into train/val/test datasets

1. clean     drop broken links (target_exists=False, out of scope: link checkers catch those), links to redirect
             stubs, links from machine-generated pages, exact duplicates, and cap boilerplate repeated across many
             pages
2. enrich    attach source page title/summary and target page title/summary/section heading from data/{site}_pages.csv
3. split     group split by source page (hash of site + from_link), so all links of a page, the mislinks generated
             from them and the mined examples from that page land in the same split. Pages with a real (mined)
             mislink go to val or test (half each), never to train: the model is trained on generated mislinks and
             evaluated on real ones. Mined paths are mapped to where the page is served today (pages move), and
             copies of a link on several pages (same anchor, target and paragraph) are put in one split
             (same_split_for_copies); so are the pages that repeat the same real mistake (real_page_splits)
4. generate  create mislinks from the correct links of the train split (url2vec.negatives): val and test have no
             generated mislinks, so evaluation is about real mislinks among correct links. Mislinks generated from
             the val and test splits' correct links are written apart, to val_generated.csv and test_generated.csv:
             url2vec.archive.pairwise.train uses them only to compare context levels per context_bin (too few
             real mislinks per bin), never to train, choose the epoch or the threshold
5. mined     add real mislinks found in commit history (label 1) and their corrected version (label 0)
6. type      mismatch_type of every link, which the one-pair model also predicts (url2vec.archive.pairwise.train):
             'correct', or the kind of mistake (url2vec.negatives.MISMATCH_TYPES: near_name, namesake, copy_paste,
             related_topic, wrong_section). Generated mislinks get the type of the strategy that made them. Real
             mislinks get the kind given when they were reviewed (mistake_kind in data/mined, from
             real_mislink_review.csv); a real mislink that was not reviewed gets it from a rule (mistake_kind_rule)

Every link keeps its whole context (the block containing it) with the character span of the anchor
(context, context_start, context_end). The window of tokens around the anchor and the context_bin are made when a
model is trained, with that model's tokenizer (url2vec.nli.add_token_window).

--page-level (decision of 3 December 2026, 01, *Page level*; used for data/processed_plausible): a link is judged by
its page only. The #section of every link and fix is removed (to_fragment, to_section, orig_to_fragment), and mislinks
whose wrong page is the page of their fix (a wrong section of the right page) are dropped, real and generated
(page_level). Off by default: data/processed is unchanged.

real_mislink_rate in stats.json: real mislinks / correct links kept, per site and overall. Evaluation weights the
correct links of val/test so that mislinks are this share of them, as on a real site (url2vec.archive.pairwise.train).

Usage:
    python -m url2vec.preprocess [--sites ...] [--neg-ratio 1.0] [--neg-weights near_name=0.3,copy_paste=0.2,...]
    python -m url2vec.preprocess --pick plausible --page-level --out-dir data/processed_plausible
"""
import argparse
import difflib
import hashlib
import json
import os
import posixpath

import numpy as np
import pandas as pd

import re
from collections import defaultdict

from . import collect, negatives
from .nli import anchor_span
from .sites import SITES, DATA_DIR, links_csv, pages_csv, mined_csv, scrape_params

PROCESSED_DIR = f'{DATA_DIR}/processed'
SPLITS = {'train': 0.8, 'val': 0.1, 'test': 0.1}
# verdicts of url2vec.mining that are real mislinks
MINED_MISLINK_VERDICTS = ('mislink_page', 'mislink_fragment')
# a real mistake that repeats another one fixed in the same commit (url2vec.mining.REPEAT): counted once, so it is not a
# row of the data, but its page goes to the split of its group like the pages of the other real mislinks
MINED_REPEAT_VERDICT = 'mislink_repeat'
# classes the model predicts: a correct link, or the kind of wrong target (one per mislink generation strategy)
TYPE_CLASSES = ('correct',) + negatives.MISMATCH_TYPES

COLUMNS = ['site', 'split', 'label', 'source', 'neg_type', 'from_link', 'from_title', 'from_summary', 'heading',
           'anchor', 'context', 'context_start', 'context_end',
           'to_link', 'to_fragment', 'to_title', 'to_summary', 'to_section', 'orig_to_link', 'orig_to_fragment',
           'commit', 'mismatch_type']


def load_pages(site: str) -> pd.DataFrame:
    return pd.read_csv(pages_csv(site), keep_default_na=False)


def clean_links(links: pd.DataFrame, site: str, max_repeats=3, seed=0, generated_pages=()):
    """Returns the human-authored, working, de-duplicated links of a site and counts of what was dropped"""
    stats = {'scraped': len(links)}
    df = links[links.target_exists.astype(str) == 'True']
    stats['broken_target'] = stats['scraped'] - len(df)
    # links to a redirect stub (a placeholder left where a page used to be, see url2vec.collect): the stub says
    # nothing about the page the author meant, so the link cannot show whether it fits its target
    if 'to_redirect_stub' in df:
        stub = df.to_redirect_stub.astype(str) == 'True'
        stats['redirect_stub_target'] = int(stub.sum())
        df = df[~stub]

    # links from generated pages: under generated_prefixes, or marked as generated in their front matter
    prefixes = tuple(SITES[site]['generated_prefixes'])
    if prefixes or len(generated_pages):
        generated = df.from_link.str.startswith(prefixes) if prefixes else pd.Series(False, index=df.index)
        generated |= df.from_link.isin(set(generated_pages))
        stats['generated_source'] = int(generated.sum())
        df = df[~generated]

    n = len(df)
    df = df[(df.anchor.str.strip() != '')]
    df = df.drop_duplicates(['from_link', 'to_link', 'to_fragment', 'anchor', 'context'])
    stats['duplicate'] = n - len(df)

    # the same link with the same text around it on many pages comes from a shared snippet or template
    n = len(df)
    key = [df.anchor.str.lower(), df.to_link, df.to_fragment, df.context]
    df = df.sample(frac=1, random_state=seed)
    df = df[df.groupby(key, sort=False).cumcount() < max_repeats].sort_index()
    stats['boilerplate'] = n - len(df)
    stats['kept'] = len(df)
    return df.reset_index(drop=True), stats


def context_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Converts links scraped or mined by older versions to the context / context_start / context_end columns:
    - sentence + paragraph (with sent_start/sent_end, para_start/para_end): the paragraph is the context, or the
      sentence when the paragraph is empty and the sentence is not
    - context_before + context_after: the context is before + anchor + after
    The anchor is taken as it reads in the context (older scrapes have spaces around inline tags: 'RegExp ( $+ )')"""
    df = df.copy()
    if 'context' not in df and 'paragraph' in df:
        para = df.paragraph.fillna('').astype(str)
        sent = df.sentence.fillna('').astype(str) if 'sentence' in df else pd.Series('', index=df.index)
        use_sent = (para.str.strip() == '') & (sent.str.strip() != '')
        df['context'] = sent.where(use_sent, para)
        df['context_start'] = df.sent_start.where(use_sent, df.para_start) if 'sent_start' in df else df.para_start
        df['context_end'] = df.sent_end.where(use_sent, df.para_end) if 'sent_end' in df else df.para_end
    elif 'context' not in df and 'context_before' in df:
        before, after = df.context_before.fillna('').astype(str), df.context_after.fillna('').astype(str)
        df['context'] = before + df.anchor + after
        df['context_start'] = before.str.len()
        df['context_end'] = before.str.len() + df.anchor.str.len()
    df = df.drop(columns=[c for c in ('sentence', 'sent_start', 'sent_end', 'paragraph', 'para_start', 'para_end',
                                      'context_before', 'context_after') if c in df])
    anchors, starts, ends = [], [], []
    for anchor, text, start, end in zip(df.anchor, df.context, df.context_start, df.context_end):
        span = anchor_span(text, start, end, '')
        piece = text[span[0]:span[1]] if span else ''
        if piece and piece.replace(' ', '') == anchor.replace(' ', ''):
            anchors.append(piece), starts.append(span[0]), ends.append(span[1])
            continue
        # the stored span does not hold the anchor: look the anchor up in the context, else keep the span
        span = anchor_span(text, -1, -1, anchor) or span
        anchors.append(anchor), starts.append(span[0] if span else -1), ends.append(span[1] if span else -1)
    df['anchor'], df['context_start'], df['context_end'] = anchors, starts, ends
    return df


def attach_pages(df: pd.DataFrame, pages: pd.DataFrame) -> pd.DataFrame:
    """Adds from_title, from_summary, to_title, to_summary, to_section (heading of the #fragment) from the pages
    table"""
    titles = dict(zip(pages.path, pages.title))
    summaries = dict(zip(pages.path, pages.summary))
    sections = {p: dict(json.loads(f)) for p, f in zip(pages.path, pages.fragments)}
    df = df.copy()
    df['from_title'] = df.from_link.map(titles).fillna('')
    df['from_summary'] = df.from_link.map(summaries).fillna('')
    df['to_title'] = df.to_link.map(titles).fillna('')
    df['to_summary'] = df.to_link.map(summaries).fillna('')
    df['to_section'] = [sections.get(t, {}).get(f, '') if f else '' for t, f in zip(df.to_link, df.to_fragment)]
    return df


def page_bucket(site: str, from_link: str) -> float:
    """Stable number in [0, 1) for a source page: the same page always gets the same number, even when data changes"""
    return int(hashlib.md5(f'{site}{from_link}'.encode()).hexdigest(), 16) % 1000 / 1000


def real_page_splits(site, mined) -> dict:
    """val or test for every page with a real mislink (or its correction): half each, by the page hash. Pages that
    repeat the same mistake (same anchor, wrong and right target) all get the split of the first of them, so a
    mistake is never in both val and test"""
    splits = {}
    repeats = defaultdict(set)
    for r in mined[mined.label == 1].itertuples():
        repeats[(r.anchor.lower().strip(), r.to_link, r.to_fragment, r.orig_to_link, r.orig_to_fragment)].add(r.from_link)
    for pages in repeats.values():
        pages = sorted(pages)
        split = next((splits[p] for p in pages if p in splits), None) or \
            ('val' if page_bucket(site, pages[0]) < 0.5 else 'test')
        for p in pages:
            splits.setdefault(p, split)
    for p in mined.from_link:
        splits.setdefault(p, 'val' if page_bucket(site, p) < 0.5 else 'test')
    return splits


def assign_split(site: str, from_link: str, holdout_site=None, real_pages=None) -> str:
    """Stable split of a source page. A page with a real mislink (real_pages, from real_page_splits) goes to val or
    test, so that every real mislink is evaluated and none is trained on"""
    if holdout_site and site == holdout_site:
        return 'test'
    if real_pages and from_link in real_pages:
        return real_pages[from_link]
    bucket = page_bucket(site, from_link)
    cumulative = 0
    for name, share in SPLITS.items():
        cumulative += share
        if bucket < cumulative:
            return name
    return 'test'


def load_mined(site: str, pages: pd.DataFrame, moved=None) -> pd.DataFrame:
    """Real mislinks (label 1) and their corrections (label 0) from url2vec.mining. Paths are mapped to where the page
    is served today (moved, from url2vec.collect.current_paths): pages have moved since the commits, and the same page
    under its old path would otherwise be split apart from its scraped version"""
    path = mined_csv(site)
    if not os.path.exists(path):
        return pd.DataFrame(columns=COLUMNS)
    mined = pd.read_csv(path, keep_default_na=False)
    mined = mined[mined.verdict.isin(MINED_MISLINK_VERDICTS + (MINED_REPEAT_VERDICT,))]
    if mined.empty:
        return pd.DataFrame(columns=COLUMNS)
    mined = context_columns(mined)
    moved = moved or {}
    for col in ('from_link', 'old_to_link', 'new_to_link'):
        mined[col] = mined[col].map(lambda path: moved.get(path, path))
    # target title/summary from today's pages table when the page still exists, so that real and generated
    # examples describe targets the same way; otherwise as mined from the commit
    titles, summaries = dict(zip(pages.path, pages.title)), dict(zip(pages.path, pages.summary))
    rows = []
    for m in mined.to_dict('records'):
        base = {k: m[k] for k in ('from_link', 'heading', 'anchor', 'context', 'context_start', 'context_end',
                                  'commit')}
        base['mistake_kind'] = m.get('mistake_kind', '')
        base['repeat'] = m['verdict'] == MINED_REPEAT_VERDICT    # dropped by build_site after the splits are set
        base['from_title'] = titles.get(m['from_link']) or m['from_title']
        base['from_summary'] = summaries.get(m['from_link'], '')
        for prefix, label, source in (('old_', 1, 'mined'), ('new_', 0, 'mined_fix')):
            rows.append({**base, 'label': label, 'source': source,
                         'neg_type': m['verdict'] if label else '',
                         'to_link': m[prefix + 'to_link'], 'to_fragment': m[prefix + 'to_fragment'],
                         'to_title': titles.get(m[prefix + 'to_link']) or m[prefix + 'to_title'],
                         'to_summary': summaries.get(m[prefix + 'to_link']) or m[prefix + 'to_summary'],
                         'to_section': m[prefix + 'to_section'],
                         'orig_to_link': m['new_to_link'] if label else '',
                         'orig_to_fragment': m['new_to_fragment'] if label else ''})
    return pd.DataFrame(rows)


def mistake_kind_rule(wrong, right, wrong_title, right_title, linked_on_page) -> str:
    """Kind of a real mistake that was not reviewed: same page -> wrong_section; same last path segment ->
    namesake; titles spelled alike -> near_name; the wrong target is linked elsewhere on the page -> copy_paste;
    else related_topic. It agrees with the reviewed kind for 60% of the reviewed mistakes (copy_paste is the
    hardest: once fixed, the page often no longer links the wrong target), so new mined mislinks should be reviewed"""
    if wrong == right:
        return 'wrong_section'
    if posixpath.basename(wrong) == posixpath.basename(right):
        return 'namesake'
    if difflib.SequenceMatcher(None, wrong_title.lower(), right_title.lower()).ratio() >= 0.6:
        return 'near_name'
    return 'copy_paste' if linked_on_page else 'related_topic'


def mismatch_types(df: pd.DataFrame, pages: pd.DataFrame, positives: pd.DataFrame) -> list:
    """'correct', or the kind of mistake of every link (see the module docstring)"""
    titles = dict(zip(pages.path, pages.title))
    on_page = positives.groupby('from_link').to_link.agg(set).to_dict()
    kinds = df.mistake_kind if 'mistake_kind' in df else pd.Series('', index=df.index)
    out = []
    for label, source, neg, kind, f, t, o, tt in zip(df.label, df.source, df.neg_type, kinds.fillna(''), df.from_link,
                                                     df.to_link, df.orig_to_link, df.to_title):
        if str(label) == '0':
            out.append('correct')
        elif source == 'generated':
            out.append(negatives.STRATEGY_TYPE[neg])
        elif kind:
            out.append(kind)
        else:
            out.append(mistake_kind_rule(t, o, tt or titles.get(t, ''), titles.get(o, ''), t in on_page.get(f, set())))
    return out


def copy_key(anchor, context, to_link, to_fragment):
    """Key of a link's copies: same anchor, target and paragraph, ignoring case and punctuation"""
    return (anchor.lower().strip(), re.sub(r'[^a-z0-9]+', ' ', context.lower()).strip(), to_link, to_fragment)


def same_split_for_copies(site, pos, mined, real_pages):
    """Split of every scraped link such that all copies of a link (copy_key) are in one split: a link of val/test
    is never also a training example. The copies follow a real mislink when one of them is the right version of it
    (its correction, on its page or another), else a page with a real mislink, else the hash of the copy.
    Returns (splits, number of links moved)"""
    forced = {}
    for r in (mined.to_dict('records') if not mined.empty else []):
        target = (r['orig_to_link'], r['orig_to_fragment']) if r['label'] == 1 else (r['to_link'], r['to_fragment'])
        forced.setdefault(copy_key(r['anchor'], r['context'], *target), r['split'])
    copies = defaultdict(list)
    for i, k in enumerate(map(copy_key, pos.anchor, pos.context, pos.to_link, pos.to_fragment)):
        copies[k].append(i)
    splits, pages, moved = pos.split.tolist(), pos.from_link.tolist(), 0
    for k, rows in copies.items():
        target = forced.get(k)
        if target is None:
            if len({splits[i] for i in rows}) == 1:
                continue
            on_real_page = [splits[i] for i in rows if pages[i] in real_pages]
            target = on_real_page[0] if on_real_page else assign_split(site, '|'.join(k))
        for i in rows:
            if splits[i] != target:
                splits[i] = target
                moved += 1
    return splits, moved


def build_site(site, neg_ratio=1.0, neg_weights=None, max_repeats=3, holdout_site=None, seed=0, pick='random'):
    links = pd.read_csv(links_csv(site), keep_default_na=False)
    pages = load_pages(site)
    generated_pages = pages.path[pages.generated.astype(str) == 'True'] if 'generated' in pages else ()
    pos, stats = clean_links(context_columns(links), site, max_repeats, seed, generated_pages)
    pos = attach_pages(pos, pages)
    pos['site'], pos['label'], pos['source'], pos['neg_type'] = site, 0, 'scraped', ''
    mined = load_mined(site, pages, collect.current_paths(**scrape_params(site)))
    real_pages = real_page_splits(site, mined) if not mined.empty else {}
    if 'repeat' in mined:
        # repeats placed their pages with their group (real_page_splits); they are not rows of the data
        stats['mined_repeats'] = int((mined.repeat & (mined.label == 1)).sum())
        mined = mined[~mined.repeat.astype(bool)].drop(columns='repeat')
    pos['split'] = [assign_split(site, f, holdout_site, real_pages) for f in pos.from_link]
    stats['eval_pages_with_real_mislinks'] = len(real_pages)
    if not mined.empty:
        mined['site'] = site
        mined['split'] = [assign_split(site, f, holdout_site, real_pages) for f in mined.from_link]
    if not holdout_site:
        pos['split'], stats['copies_moved_split'] = same_split_for_copies(site, pos, mined, real_pages)
    if not mined.empty:
        # a correction that is still on the site today was already scraped
        scraped = set(zip(pos.from_link, pos.to_link, pos.to_fragment, pos.anchor))
        fix = mined.source == 'mined_fix'
        dup = [k in scraped for k in zip(mined.from_link, mined.to_link, mined.to_fragment, mined.anchor)]
        mined = mined[~(fix & pd.Series(dup, index=mined.index))]
    stats['mined_mislinks'] = int((mined.label == 1).sum()) if not mined.empty else 0
    stats['mined_fixes'] = int((mined.label == 0).sum()) if not mined.empty else 0

    # targets that authors linked with the same anchor text are valid for it and never used as wrong targets. For the
    # training mislinks only training links count, so that val/test labels do not shape the training data; the test
    # diagnostic (never trained on) uses all correct links, to avoid generating 'mislinks' that are correct
    lookup = negatives.SitePages(pages, pos[pos.split == 'train'])
    diagnostic_lookup = negatives.SitePages(pages, pd.concat([pos, mined[mined.label == 0]]) if not mined.empty else pos)
    frames = [pos, mined]

    def generate(split, offset, lookup):
        gen = negatives.generate_mislinks(pos[pos.split == split], lookup, neg_ratio, neg_weights, seed + offset, pick)
        if gen.empty:
            return gen
        page_columns = ['from_title', 'from_summary', 'to_title', 'to_summary', 'to_section']
        gen = attach_pages(gen.drop(columns=page_columns), pages)
        gen['label'], gen['source'] = 1, 'generated'
        return gen

    # mislinks are generated for training; val and test are evaluated on real mislinks. Those generated from the
    # val and test pages are kept apart for the context diagnostic ({split}_generated.csv)
    gen = generate('train', 0, lookup)
    if not gen.empty:
        frames.append(gen)
    diagnostics = {split: generate(split, offset, diagnostic_lookup) for split, offset in (('val', 1), ('test', 2))}
    df = pd.concat([f for f in frames if not f.empty], ignore_index=True)
    for col in COLUMNS:
        if col not in df:
            df[col] = ''
    stats['generated'] = int((df.source == 'generated').sum())
    stats['by_neg_type'] = df[df.label == 1].neg_type.value_counts().to_dict()
    df['mismatch_type'] = mismatch_types(df, pages, pos)
    stats['by_mismatch_type'] = df.mismatch_type.value_counts().to_dict()
    stats['real_by_mismatch_type'] = df[df.source == 'mined'].mismatch_type.value_counts().to_dict()
    for split, diagnostic in diagnostics.items():
        if diagnostic.empty:
            diagnostics[split] = pd.DataFrame(columns=COLUMNS)
            continue
        for col in COLUMNS:
            if col not in diagnostic:
                diagnostic[col] = ''
        diagnostic['mismatch_type'] = diagnostic.neg_type.map(negatives.STRATEGY_TYPE)
        diagnostics[split] = diagnostic[COLUMNS]
        stats[f'{split}_generated'] = len(diagnostic)
    return df[COLUMNS], diagnostics, stats


def page_level(df: pd.DataFrame) -> tuple:
    """--page-level: removes every #section and drops the mislinks to a wrong section of the right page. Links that
    differed only by their section become one: a correct link is kept once, and a generated mislink that is now a
    correct link of its split is dropped. Returns the rows kept, and per site the real mislinks and the scraped correct
    links dropped"""
    same_page = (df.label == 1) & (df.to_link == df.orig_to_link)
    dropped = {'real': df[same_page & (df.source == 'mined')].site.value_counts().to_dict()}
    df = df[~same_page].copy()
    df['to_fragment'], df['to_section'], df['orig_to_fragment'] = '', '', ''
    key = ['split', 'site', 'from_link', 'anchor', 'context', 'to_link']
    copy = (df.label == 0) & df.duplicated(key)
    dropped['scraped'] = df[copy & (df.source == 'scraped')].site.value_counts().to_dict()
    df = df[~copy]
    correct = set(map(tuple, df.loc[df.label == 0, key].itertuples(index=False)))
    now_correct = (df.source == 'generated') & np.array([k in correct for k in map(tuple, df[key].itertuples(index=False))])
    return df[~now_correct], dropped


def parse_weights(text):
    if not text:
        return None
    weights = {}
    for item in text.split(','):
        name, value = item.split('=')
        if name not in negatives.STRATEGIES:
            raise ValueError(f'unknown mislink strategy {name!r}, expected one of {list(negatives.STRATEGIES)}')
        weights[name] = float(value)
    return weights


def main():
    parser = argparse.ArgumentParser(description='Build train/val/test NLI datasets from scraped and mined links.')
    parser.add_argument('--sites', nargs='*', default=list(SITES), choices=list(SITES))
    parser.add_argument('--neg-ratio', type=float, default=1.0, help='generated mislinks per correct link')
    parser.add_argument('--neg-weights', default='', help='ex. near_name=0.3,copy_paste=0.2,namesake=0.15,sibling=0.1,similar=0.1,fragment=0.15')
    parser.add_argument('--max-repeats', type=int, default=3, help='max copies of the same link and text around it')
    parser.add_argument('--holdout-site', default=None, choices=list(SITES), help='put a whole site in test')
    parser.add_argument('--out-dir', default=PROCESSED_DIR)
    parser.add_argument('--seed', type=int, default=0)
    parser.add_argument('--pick', default='random', choices=negatives.PICKS,
                        help="how a generated mislink's wrong target is chosen (url2vec/negatives.py)")
    parser.add_argument('--page-level', action='store_true',
                        help='judge links by their page only: remove #sections, drop wrong-section mislinks')
    args = parser.parse_args()

    frames, diagnostics, all_stats = [], defaultdict(list), {}
    for site in args.sites:
        df, diagnostic, stats = build_site(site, args.neg_ratio, parse_weights(args.neg_weights), args.max_repeats,
                                           args.holdout_site, args.seed, args.pick)
        frames.append(df)
        for split, part in diagnostic.items():
            diagnostics[split].append(part)
        all_stats[site] = stats
        print(f'== {site}: {json.dumps(stats)}')
    data = pd.concat(frames, ignore_index=True)[COLUMNS]
    if args.page_level:
        data, dropped = page_level(data)
        diagnostics = {split: [page_level(part)[0] for part in parts] for split, parts in diagnostics.items()}
        for site in args.sites:
            for kind, stat in (('real', 'mined_mislinks'), ('scraped', 'kept')):
                all_stats[site][f'page_level_dropped_{kind}'] = dropped[kind].get(site, 0)
                all_stats[site][stat] -= dropped[kind].get(site, 0)
    # share of real mislinks among correct links: a lower bound of how often a link is a mislink on these sites (only
    # mislinks that were found and fixed in the mined history are counted)
    mislinks = {s: all_stats[s]['mined_mislinks'] for s in args.sites}
    correct = {s: all_stats[s]['kept'] for s in args.sites}
    all_stats['real_mislink_rate'] = {
        'overall': round(sum(mislinks.values()) / max(sum(correct.values()), 1), 6),
        'by_site': {s: round(mislinks[s] / max(correct[s], 1), 6) for s in args.sites},
        'real_mislinks': sum(mislinks.values()), 'correct_links': sum(correct.values())}
    print(f"== real mislink rate: {all_stats['real_mislink_rate']}")

    os.makedirs(args.out_dir, exist_ok=True)
    for split in SPLITS:
        part = data[data.split == split].sample(frac=1, random_state=args.seed)
        part.to_csv(f'{args.out_dir}/{split}.csv', index=False)
    # generated mislinks of the val and test pages, only for the context diagnostic (see module docstring)
    for split, parts in diagnostics.items():
        pd.concat(parts, ignore_index=True).sample(frac=1, random_state=args.seed).to_csv(
            f'{args.out_dir}/{split}_generated.csv', index=False)
    summary = data.groupby(['split', 'label', 'source']).size().unstack(fill_value=0)
    print(summary)
    all_stats['splits'] = {s: {str(k): int(v) for k, v in data[data.split == s].label.value_counts().items()}
                           for s in SPLITS}
    all_stats['args'] = vars(args)
    if args.pick == 'random':   # the default is not recorded, so data built before --pick existed keeps its hash
        del all_stats['args']['pick']
    if not args.page_level:     # likewise
        del all_stats['args']['page_level']
    with open(f'{args.out_dir}/stats.json', 'w') as f:
        json.dump(all_stats, f, indent=2, default=str)


if __name__ == '__main__':
    main()
