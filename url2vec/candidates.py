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

CandidateFinder is what the archived one-pair model scored (each candidate as a separate pair; own / margin / both
scores, `score` command: url2vec/archive/pairwise/candidates.py, a frozen copy of this module from before the scoring
was moved there).

The candidate-comparison model (02_model_finetuning.ipynb) uses Retriever instead (decision, 3 December 2026, O2):
searches that use no mistake categories, and one ranked list per link.

    link-keyed (what the link says)
        anchor_title     best n pages whose title is spelled like the anchor (character n-grams)
        link_text        best n pages whose title + summary match anchor + context (word TF-IDF)
        same_anchor      targets that other pages link with the same anchor text (all of them)
        page_links       the other targets linked from the same page (all of them)
    neighbourhood of the own target (a generic "mistakes land near the intended page"; the own target is described
    from the data row, to_title and to_summary, never looked up in today's pages)
        tree             pages within 2 steps of the own target in the site tree (best n by fit to the link)
        name             pages whose title is spelled like the own target's (best n), and pages with the same last
                         path segment (best n by fit to the link)
        content          pages whose title + summary are like the own target's (best n)

The pool is ranked by fit to the link (negatives.SitePages.fit, read only: the generator uses it too and must not
change), ties by path. Links are judged by their page only (decision of 3 December 2026, preprocess --page-level):
the lists hold pages, never sections.

    retriever = Retriever(pages_df, links_df, n=3)
    retriever.ranked(link)     # [paths], best first
"""
import json
import posixpath
from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import linear_kernel

from . import negatives, preprocess
from .sites import DATA_DIR, links_csv

REVIEW_CSV = f'{DATA_DIR}/mined/real_mislink_review.csv'
RANKED = ('anchor_title', 'anchor_context_text', 'near_name', 'similar', 'sibling')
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


LINK_SOURCES = ('anchor_title', 'link_text', 'same_anchor', 'page_links')
NEIGHBOURHOOD_SOURCES = ('tree', 'name', 'content')


class Retriever(CandidateFinder):
    """Candidate targets for the comparison model, in one ranked list (module docstring; decision, 3 December 2026).
    n = how many each ranked search keeps (3: chosen on generated training mislinks, 01_data_preprocessing.ipynb,
    *One ranked list*); use = the searches (all of them, except to compare versions)"""

    def __init__(self, pages: pd.DataFrame, links: pd.DataFrame, n=3, use=LINK_SOURCES + NEIGHBOURHOOD_SOURCES):
        super().__init__(pages, links, k=n)
        self.use = use      # the searches used (a subset only to compare versions)

    def _best_by_fit(self, link, paths):
        paths = sorted(set(paths))
        if len(paths) <= self.k:
            return paths
        scores = self.site.fit(link, paths)
        return [paths[i] for i in np.argsort(-scores, kind='stable')[:self.k]]

    def tree(self, path: str) -> list:
        """Pages within 2 steps of path in the site tree: parent, grandparent, siblings, children, grandchildren"""
        site = self.site
        parent = posixpath.dirname(path.rstrip('/'))
        out = [p for p in (parent, posixpath.dirname(parent)) if p in site._row]
        out += site.children.get(parent, [])
        kids = site.children.get(path, [])
        out += kids + [g for c in kids for g in site.children.get(c, [])]
        return [p for p in out if p != path]

    def sources(self, link) -> dict:
        """{source: candidate paths} for one link (a row with anchor, context, from_link, to_link, to_title,
        to_summary); the own target excluded, its own page kept"""
        own, page, anchor, a = link.to_link, link.from_link, link.anchor, link.anchor.lower()
        title = link.to_title
        out = {'anchor_title': self._top(linear_kernel(self._chars.transform([anchor]), self._titles)[0]),
               'link_text': self._top(linear_kernel(self._words.transform([f'{anchor} {link.context}']), self._texts)[0]),
               'same_anchor': sorted({t for f, t in self.anchor_links.get(a, ()) if f != page}),
               # the same link (same anchor and target) is not evidence for itself
               'page_links': sorted({t for aa, t in self.page_links.get(page, ()) if aa != a}),
               'tree': self._best_by_fit(link, self.tree(own)),
               'name': (self._top(linear_kernel(self._chars.transform([title]), self._titles)[0]) if title else [])
                       + self._best_by_fit(link, [p for p in self.site.by_leaf.get(posixpath.basename(own), []) if p != own]),
               'content': self._top(linear_kernel(self._words.transform([f'{title}. {link.to_summary}']), self._texts)[0])}
        return {s: [p for p in v if p != own] for s, v in out.items() if s in self.use}

    def ranked(self, link) -> list:
        """The candidate pages, best fit to the link first (ties by path)"""
        return rank_pool(self.site, link, self.candidates(link))

    def own_fit(self, link) -> float:
        """The fit of the own target on the scale of ranked(), from the data row (to_title, to_summary), so a target
        that is no longer on the site is not scored 0"""
        site = self.site
        chars = site._title_vec.transform([link.to_title]) @ site._title_vec.transform([link.anchor]).T
        words = site._text_vec.transform([f'{link.to_title}. {link.to_summary}']) @ \
            site._text_vec.transform([f'{link.anchor} {link.context}']).T
        return float(chars.toarray()[0, 0] + words.toarray()[0, 0])


def rank_pool(site: negatives.SitePages, link, pool) -> list:
    """pool sorted by fit to the link (SitePages.fit), best first, ties by path"""
    pool = sorted(set(pool))
    return [pool[i] for i in np.argsort(-site.fit(link, pool), kind='stable')] if pool else []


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


# Candidate rounds for the comparison model (decision, 3 December 2026, O9): built once per data folder into a folder
# of their own, so that data/processed_plausible (and the archived trainer's fingerprints) stay unchanged and the GPU
# never spends time on retrieval (about 30 minutes for all splits on the M1)
CANDIDATES_DIR = f'{DATA_DIR}/candidates'
RETRIEVER_VERSION = 'retriever_v1'
MAX_PAGES = 21          # O4: at most 21 other pages, 7 rounds of 3
KEY = ['site', 'from_link', 'anchor', 'to_link']


def file_hash(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()[:12]


def build_rounds(df: pd.DataFrame, retrievers: dict, stress=False) -> pd.DataFrame:
    """One row per link of df (same order): `row` (its position in df), the key columns and `pages` (a JSON list, best
    first, cut at MAX_PAGES). stress=True: the fix is taken out of the ranked list before it is cut (the stress test
    for missing fixes), so a link still gets up to MAX_PAGES other pages"""
    out = []
    for i, r in enumerate(df.itertuples(index=False)):
        f = retrievers[r.site]
        fix_page = r.orig_to_link if stress else None
        pages = [p for p in f.ranked(r) if p != fix_page][:MAX_PAGES]
        out.append({'row': i, **{k: getattr(r, k) for k in KEY}, 'pages': json.dumps(pages)})
    return pd.DataFrame(out)


def build(data_dir=f'{DATA_DIR}/processed_plausible', out_dir=None, splits=('train', 'val', 'test'), max_links=None):
    """Writes {out_dir}/{split}.csv for every split, val_stress.csv (the real validation mislinks without their fix) and
    stats.json (hashes of what the rounds were built from). max_links: a quick check on the first links of each split"""
    import os
    import time
    from . import sites
    out_dir = out_dir or f'{CANDIDATES_DIR}/{RETRIEVER_VERSION}'
    os.makedirs(out_dir, exist_ok=True)
    review = pd.read_csv(REVIEW_CSV, keep_default_na=False)
    retrievers = {}
    for site in sites.SITES:
        links = drop_fixes(pd.read_csv(links_csv(site), keep_default_na=False), review)
        retrievers[site] = Retriever(preprocess.load_pages(site), links)
    counts = {}
    for split in splits:
        start = time.perf_counter()
        df = pd.read_csv(f'{data_dir}/{split}.csv', keep_default_na=False)
        df = df.head(max_links) if max_links else df
        rounds = build_rounds(df, retrievers)
        rounds.to_csv(f'{out_dir}/{split}.csv', index=False)
        counts[split] = len(rounds)
        print(f'{split}: {len(rounds)} links ({time.perf_counter() - start:.0f} s)', flush=True)
        if split == 'val':
            real = df[df.source == 'mined']
            stress = build_rounds(real, retrievers, stress=True)
            stress['row'] = real.index.to_numpy()     # positions in val.csv (df has a fresh RangeIndex)
            stress.to_csv(f'{out_dir}/val_stress.csv', index=False)
            counts['val_stress'] = len(stress)
    inputs = [f'{data_dir}/{s}.csv' for s in splits] + [sites.pages_csv(s) for s in sites.SITES] + \
        [links_csv(s) for s in sites.SITES] + [REVIEW_CSV, __file__, negatives.__file__]
    stats = {'retriever': RETRIEVER_VERSION, 'data_dir': data_dir, 'n': next(iter(retrievers.values())).k,
             'max_pages': MAX_PAGES, 'max_links': max_links,
             'links': counts, 'inputs': {os.path.relpath(p): file_hash(p) for p in inputs}}
    with open(f'{out_dir}/stats.json', 'w') as f:
        json.dump(stats, f, indent=2)
    return stats


def load_rounds(split: str, df: pd.DataFrame, rounds_dir=None) -> pd.DataFrame:
    """The candidate lists of a split, checked against its rows (same order and key), with `pages` as lists"""
    rounds = pd.read_csv(f'{rounds_dir or f"{CANDIDATES_DIR}/{RETRIEVER_VERSION}"}/{split}.csv', keep_default_na=False)
    if split != 'val_stress':
        mine = df[KEY].astype(str).reset_index(drop=True)
        if len(rounds) != len(df) or not rounds[KEY].astype(str).equals(mine):
            raise ValueError(f'the candidate rounds of {split} do not match its rows: rebuild them '
                             f'(python -m url2vec.candidates build)')
    rounds['pages'] = rounds.pages.map(json.loads)
    return rounds


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Candidate targets of links (url2vec.candidates).')
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('build', help='build the candidate rounds of every split (comparison model; O9)')
    p.add_argument('--data-dir', default=f'{DATA_DIR}/processed_plausible')
    p.add_argument('--out-dir', default=None, help=f'default: {CANDIDATES_DIR}/{RETRIEVER_VERSION}')
    p.add_argument('--max-links', type=int, default=None, help='quick check: only the first links of each split')
    args = parser.parse_args()
    if args.command == 'build':
        build(args.data_dir, args.out_dir, max_links=args.max_links)


if __name__ == '__main__':
    main()
