"""
Generating Mislink Data

A mislink is a link whose target is a real, working page/section that is not the one the author meant
(unlike a broken link, which a link checker already catches). Generated mislinks keep the context of a correct
link (anchor, text around it, source page) and only change where it points, so the model has to look at
the target to tell them apart.

Every mislink has a mismatch type, one of the kinds of mistake found by reviewing the real mined mislinks
(MISMATCH_TYPES; the model predicts it). Each type is made by one or more strategies:

    near_name      near_name   a page whose title is spelled like the right one (replace() / replaceAll())
    namesake       namesake    a page with the same name in another folder (Document / Element: keyup event)
    copy_paste     copy_paste  the target of another link on the same page (same heading first): a link copied
                               from a neighbour and not changed
    related_topic  sibling     a page next to the right one in the site tree (the wrong sidebar item)
                   similar     a page whose title + summary is among the most similar to the right one (TF-IDF)
                   parent_child  (pick='plausible' only) a parent or child page of the right one, up to 2 levels:
                               the overview page where a specific page existed, or the reverse
    wrong_section  fragment    right page, another section

Each strategy is a function registered with @strategy(name, mismatch_type). It receives the positive links of one
split and a SitePages lookup, and returns a DataFrame of mislinks (same columns as the positives, with
to_link/to_fragment changed). To add a new mislink pattern, write a function and register it:

    @strategy('my_pattern', 'related_topic')
    def my_pattern(pos: pd.DataFrame, pages: SitePages, rng: np.random.Generator, n: int) -> pd.DataFrame:
        ...

then give it a weight in DEFAULT_WEIGHTS (or pass --neg-weights my_pattern=0.2 to url2vec.preprocess).

How the wrong target is picked among a strategy's candidates (pick, --pick of url2vec.preprocess):

    random  uniformly (the default; the data of steps 1-2)
    fit     among the FIT_TOP candidates that fit the link best (anchor spelled like the title + anchor and context
            like the title and summary, SitePages.fit), from a wider pool (FIT_POOL_K instead of SIMILAR_TOP_K).
            Candidates that fit at least as well as the right target are skipped: they may well be correct. Real
            wrong targets fit the link (an author picked them), most random ones do not (url2vec.realism)
    near    like fit for related_topic (sibling, similar); for near_name, copy_paste and namesake, the candidates
            closest to the right target in the site tree first, then those whose title is spelled most like the
            right one (near_name takes them from the right target's folder). That is what the real ones look like:
            12 of the 13 real near_name mistakes of validation (with both pages still on the site) are in the right
            target's folder, 9 of them the 1st or 2nd most alike title there; all 5 copy_paste are in it too, and
            namesakes are close cousins (median 4 steps). Real related_topic mistakes are not closer (4.5 steps)
    plausible
            (decision, 1 December 2026; 01_data_preprocessing.ipynb, *A generator without tells*) a real wrong target
            looks like the right choice for the link: its title is spelled like the anchor and like the right
            target's, and the anchor and context fit it. Each type keeps its relation to the right target and picks
            among the FIT_TOP most plausible candidates (SitePages.plausibility; for wrong_section, the headings that
            fit the anchor and context). near_name takes its candidates from the right target's folder and the pages
            spelled most like it, within NEAR_MAX_STEPS of the right target; related_topic (sibling and similar)
            from both the siblings and the similar pages, not the siblings alone. Unlike fit, nothing is skipped for
            fitting as well as the right target (that skip mostly removed realistic mistakes and ties at 0). The
            same-anchor exclusion applies only to anchors linked to at most RULE_A_MAX_TARGETS pages: for an
            ambiguous name or a generic phrase ("type", "width", "here"), another author's target says nothing.
            Stub pages (no summary, or "This page is a stub.") are kept as wrong targets only as often as correct
            links point to stubs, so a stub target does not signal a mislink. Since 2 December 2026 it also makes
            parent/child mistakes (strategy parent_child, shares PLAUSIBLE_WEIGHTS): about 1 real mislink in 5 to
            another page is one, and the other strategies never pick a parent or child of the right target
"""
import json
import posixpath
from collections import defaultdict

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.neighbors import NearestNeighbors

STRATEGIES = {}
STRATEGY_TYPE = {}          # strategy -> mismatch type
# kinds of mistake found by reviewing the real mislinks (01_data_preprocessing.ipynb); the model predicts them
MISMATCH_TYPES = ('near_name', 'namesake', 'copy_paste', 'related_topic', 'wrong_section')
# share of the generated mislinks that each strategy produces: about the share of each kind among the 90 real
# mistakes (near_name 32%, copy_paste 20%, related_topic 20%, namesake 17%, wrong_section 11%)
DEFAULT_WEIGHTS = {'near_name': 0.30, 'copy_paste': 0.20, 'namesake': 0.15, 'sibling': 0.10, 'similar': 0.10,
                   'fragment': 0.15}
# pick='plausible' (decision, 2 December 2026): shares of the 128 real mistakes after the parent/child relinks were
# read (related_topic 51, of which 22 parent/child; near_name 30; namesake 18; copy_paste 18; wrong_section 11).
# wrong_section gets a little more, as before, because only links with a #fragment can be made into one. DEFAULT_WEIGHTS
# stays as it was, so that pick='random' still builds the data of steps 1-2
PLAUSIBLE_WEIGHTS = {'near_name': 0.23, 'copy_paste': 0.14, 'namesake': 0.14, 'sibling': 0.11, 'similar': 0.11,
                     'parent_child': 0.17, 'fragment': 0.10}
PARENT_CHILD_LEVELS = 2     # 21 of the 22 real parent/child mistakes are 1 or 2 levels apart
PARENT_CHILD_UP = 0.75      # 17 of the 22 linked the more general page (an ancestor of the right target)
PARENT_CHILD_ONE_LEVEL = 0.8    # 18 of the 22 are 1 level apart
# pick='plausible' (decision, 2 December 2026): copy_paste and namesake drawn in the mix of the real ones, so that they
# are as confusable as real ones are. Of the 18 real copy_paste mistakes, 12 copied a link to a page in the right
# target's folder; of the 18 real namesakes, 14 have a title spelled like the right one (NAMESAKE_ALIKE_TITLE or more)
COPY_PASTE_SAME_FOLDER = 0.67
NAMESAKE_ALIKE = 0.78
NAMESAKE_ALIKE_TITLE = 0.3   # SitePages.title_similarity (character n-gram cosine)
SIMILAR_TOP_K = 5
PICKS = ('random', 'fit', 'near', 'plausible')
FIT_POOL_K = 20     # pool of near_name / similar candidates with pick='fit'
FIT_TOP = 2         # pick='fit' chooses at random among this many best-fitting candidates
RULE_A_MAX_TARGETS = 3   # pick='plausible': the same-anchor exclusion only for anchors linked to at most 3 pages
NEAR_MAX_STEPS = 4       # pick='plausible': near_name candidates within this many steps of the right target
STUB_SUMMARIES = ('', 'This page is a stub.')


def strategy(name, mismatch_type=None):
    """Registers a mislink strategy; mismatch_type (default: the name) is the type of the mislinks it makes"""
    if (mismatch_type or name) not in MISMATCH_TYPES:
        raise ValueError(f'unknown mismatch type {mismatch_type or name!r}, expected one of {MISMATCH_TYPES}')

    def register(fn):
        STRATEGIES[name] = fn
        STRATEGY_TYPE[name] = mismatch_type or name
        return fn
    return register


def tree_distance(a: str, b: str) -> int:
    """Steps between two paths in the site tree (up to their common folder, then down)"""
    a, b = [s for s in a.split('/') if s], [s for s in b.split('/') if s]
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return len(a) + len(b) - 2 * n


def is_related(a: str, b: str) -> bool:
    """True if a and b are the same page or one is an ancestor of the other (ex. a section index and its child)"""
    return a == b or a.startswith(b.rstrip('/') + '/') or b.startswith(a.rstrip('/') + '/')


class SitePages:
    """Lookup of the pages of one site: metadata, directory siblings, similar pages and valid targets per anchor"""

    def __init__(self, pages: pd.DataFrame, positives: pd.DataFrame):
        self.pages = pages.set_index('path', drop=False)
        self.paths = self.pages.index.to_numpy()
        self.fragments = {p: [(f, t) for f, t in json.loads(fr) if t]
                          for p, fr in zip(self.pages.path, self.pages.fragments)}

        self.children = defaultdict(list)
        for path in self.paths:
            self.children[posixpath.dirname(path)].append(path)

        # targets that some author linked with the same anchor text are considered valid for that anchor
        self.valid_targets = positives.groupby(positives.anchor.str.lower()).to_link.agg(set).to_dict()
        # and the #sections they linked with it (used by the fragment strategy)
        self.valid_sections = defaultdict(set)
        for a, t, f in zip(positives.anchor.str.lower(), positives.to_link, positives.to_fragment):
            self.valid_sections[a].add((t, f))

        # links of each source page (copy_paste), and pages by the last segment of their path (namesake)
        self.page_links = defaultdict(list)
        for f, t, fr, h in zip(positives.from_link, positives.to_link, positives.to_fragment, positives.heading):
            self.page_links[f].append((t, fr, h))
        self.by_leaf = defaultdict(list)
        for path in self.paths:
            self.by_leaf[posixpath.basename(path)].append(path)
        # titles spelled alike (near_name): character n-grams of the titles
        titles = self.pages.title.fillna('').to_numpy()
        self._title_vec = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4), lowercase=True)
        self._title_tfidf = self._title_vec.fit_transform(titles)
        self._title_nn = NearestNeighbors(n_neighbors=min(len(self.paths), SIMILAR_TOP_K * 4 + 1),
                                          metric='cosine').fit(self._title_tfidf)
        self._near = {}

        text = (self.pages.title + '. ' + self.pages.summary).fillna('').to_numpy()
        self._text_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1, stop_words='english')
        self._tfidf = self._text_vec.fit_transform(text)
        self._nn = NearestNeighbors(n_neighbors=min(len(self.paths), SIMILAR_TOP_K * 4 + 1), metric='cosine').fit(self._tfidf)
        self._row = {p: i for i, p in enumerate(self.paths)}
        self._similar = {}
        self.pick_mode = 'random'
        self.pool_k = SIMILAR_TOP_K
        # pages with nothing to describe them (pick='plausible' keeps them as wrong targets at the correct-link rate)
        self.is_stub = {p: str(s).strip() in STUB_SUMMARIES for p, s in zip(self.pages.path, self.pages.summary)}

    def fit(self, row, paths) -> np.ndarray:
        """How well each page fits the link: anchor spelled like its title (character n-grams) + anchor and context
        like its title and summary (word TF-IDF), cosine similarities (0 for a page that is not in the table)"""
        idx = [self._row.get(p, -1) for p in paths]
        known = np.array([i >= 0 for i in idx])
        out = np.zeros(len(paths))
        if known.any():
            rows = [i for i in idx if i >= 0]
            chars = self._title_tfidf[rows] @ self._title_vec.transform([row.anchor]).T
            words = self._tfidf[rows] @ self._text_vec.transform([f'{row.anchor} {row.context}']).T
            out[known] = chars.toarray().ravel() + words.toarray().ravel()
        return out

    def section_fit(self, row, page, fragments, with_context=False) -> np.ndarray:
        """How well each section of page fits the anchor: anchor (with_context: anchor + context) spelled like the
        section heading"""
        titles = dict(self.fragments.get(page, []))
        heads = self._title_vec.transform([titles.get(f, '') for f in fragments])
        query = f'{row.anchor} {row.context}' if with_context else row.anchor
        return (heads @ self._title_vec.transform([query]).T).toarray().ravel()

    def title_similarity(self, paths, path) -> np.ndarray:
        """How alike the titles of paths are spelled to the title of path (character n-gram cosine)"""
        i = self._row.get(path)
        idx = [self._row.get(p, -1) for p in paths]
        out = np.zeros(len(paths))
        if i is None:
            return out
        known = [j for j in idx if j >= 0]
        if known:
            out[[k for k, j in enumerate(idx) if j >= 0]] = (self._title_tfidf[known] @ self._title_tfidf[i].T).toarray().ravel()
        return out

    def pick(self, cands, row, rng, kind='page', by='fit'):
        """One of cands (pick_mode, see the module docstring), or None when no candidate is left. kind: 'page'
        (paths), 'link' ((path, fragment, ...) tuples) or 'section' (fragments of row.to_link). by (pick 'near'
        only): 'fit' ranks by fit to the link, 'name' by closeness in the site tree, then title spelled like the
        right target's"""
        if self.pick_mode == 'random':
            return cands[rng.integers(len(cands))]
        if self.pick_mode == 'plausible':
            if kind == 'section':
                scores = self.section_fit(row, row.to_link, list(cands), with_context=True)
            else:
                scores = self.plausibility(row, [c[0] for c in cands] if kind == 'link' else list(cands))
            order = np.argsort(-scores, kind='stable')[:FIT_TOP]
            return cands[order[rng.integers(len(order))]]
        if kind == 'section':
            scores = self.section_fit(row, row.to_link, list(cands) + [row.to_fragment])
        else:
            paths = [c[0] for c in cands] if kind == 'link' else list(cands)
            scores = self.fit(row, paths + [row.to_link])
        scores, right = scores[:-1], scores[-1]
        if self.pick_mode == 'near' and kind != 'section' and by == 'name':
            dist = np.array([tree_distance(p, row.to_link) for p in paths])
            ranked = np.lexsort((-self.title_similarity(paths, row.to_link), dist))   # closest, then most alike
        else:
            ranked = np.argsort(-scores, kind='stable')
        order = [i for i in ranked if scores[i] < right][:FIT_TOP]
        return cands[order[rng.integers(len(order))]] if order else None

    def plausibility(self, row, paths) -> np.ndarray:
        """pick='plausible': how much each page looks like the right choice for the link: its fit to the link (fit)
        plus how alike its title is spelled to the right target's (title_similarity)"""
        return self.fit(row, paths) + self.title_similarity(paths, row.to_link)

    def anchor_is_specific(self, row) -> bool:
        """False with pick='plausible' for an anchor linked to more than RULE_A_MAX_TARGETS pages (an ambiguous
        name or a generic phrase): then the targets other authors gave it are no evidence of a valid target"""
        return self.pick_mode != 'plausible' or \
            len(self.valid_targets.get(row.anchor.lower(), ())) <= RULE_A_MAX_TARGETS

    def excluded(self, row) -> set:
        valid = self.valid_targets.get(row.anchor.lower(), set()) if self.anchor_is_specific(row) else set()
        return valid | {row.to_link, row.from_link}

    def related_pool(self, path: str):
        """pick='plausible', related_topic: the siblings and the most similar pages of path, without repeats"""
        return list(dict.fromkeys(self.siblings(path) + self.similar(path)[:self.pool_k]))

    def allowed(self, cand: str, row, excluded: set) -> bool:
        return cand not in excluded and not is_related(cand, row.to_link) and not is_related(cand, row.from_link)

    def ancestors(self, path: str, levels=PARENT_CHILD_LEVELS):
        """The pages above path in the site tree, nearest first, one per level (a folder without a page of its own
        ends the list, so that position i is always i + 1 levels up)"""
        out, parent = [], posixpath.dirname(path.rstrip('/'))
        for _ in range(levels):
            if parent in ('', '/') or parent not in self._row:
                break
            out.append(parent)
            parent = posixpath.dirname(parent)
        return out

    def descendants(self, path: str, levels=PARENT_CHILD_LEVELS, only_last=False):
        """The pages below path in the site tree, up to `levels` levels (only_last: only those exactly `levels` down)"""
        out, layer = [], [path]
        for _ in range(levels):
            layer = [c for p in layer for c in self.children.get(p, [])]
            out = layer if only_last else out + layer
        return out

    def siblings(self, path: str, levels=2):
        """Pages in the same directory as path, else in the parent's directory (up to `levels` levels up)"""
        parent = posixpath.dirname(path)
        for _ in range(levels):
            found = [p for p in self.children.get(parent, []) if p != path]
            if found:
                return found
            # cousins: children of the parent's siblings
            grand = posixpath.dirname(parent)
            found = [c for s in self.children.get(grand, []) for c in self.children.get(s, []) if c != path]
            if found:
                return found
            parent = grand
        return []

    def near_names(self, path: str):
        """Pages whose title is spelled most like the title of path (character n-grams), most alike first"""
        if path not in self._near:
            i = self._row.get(path)
            if i is None or not self.pages.title.iloc[i]:
                return []
            _, idx = self._title_nn.kneighbors(self._title_tfidf[i])
            self._near[path] = [self.paths[j] for j in idx[0] if j != i]
        return self._near[path]

    def namesakes(self, path: str):
        """Pages with the same last path segment as path, in another folder, and another title: two pages with the
        same title describe the same thing in two places (ex. MDN glossary entry and reference page), which the
        review of real mislinks did not count as a mistake"""
        title = str(self.pages.title.get(path, '')).strip().lower()
        return [p for p in self.by_leaf.get(posixpath.basename(path), [])
                if posixpath.dirname(p) != posixpath.dirname(path)
                and str(self.pages.title.get(p, '')).strip().lower() != title]

    def similar(self, path: str):
        """Pages most similar to path by title + summary (TF-IDF cosine), most similar first"""
        if path not in self._similar:
            i = self._row.get(path)
            if i is None:
                return []
            _, idx = self._nn.kneighbors(self._tfidf[i])
            self._similar[path] = [self.paths[j] for j in idx[0] if j != i]
        return self._similar[path]


def _replace_target(rows: list, targets: list, kind: str) -> pd.DataFrame:
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out['orig_to_link'] = out['to_link']
    out['orig_to_fragment'] = out['to_fragment']
    out['to_link'] = [t[0] for t in targets]
    out['to_fragment'] = [t[1] for t in targets]
    out['neg_type'] = kind
    return out


@strategy('sibling', 'related_topic')
def sibling(pos, pages: SitePages, rng, n):
    """Target replaced with a page next to it in the site tree (ex. picking the wrong item in a sidebar)"""
    rows, targets = [], []
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if len(rows) >= n:
            break
        excluded = pages.excluded(row)
        pool = pages.related_pool(row.to_link) if pages.pick_mode == 'plausible' else pages.siblings(row.to_link)
        cands = [c for c in pool if pages.allowed(c, row, excluded)]
        target = pages.pick(cands, row, rng) if cands else None
        if target is not None:
            rows.append(row._asdict())
            targets.append((target, ''))
    return _replace_target(rows, targets, 'sibling')


@strategy('similar', 'related_topic')
def similar(pos, pages: SitePages, rng, n):
    """Target replaced with one of the pages whose title/summary is most similar to the correct target"""
    rows, targets = [], []
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if len(rows) >= n:
            break
        excluded = pages.excluded(row)
        if pages.pick_mode == 'plausible':
            cands = [c for c in pages.related_pool(row.to_link) if pages.allowed(c, row, excluded)]
        else:
            cands = [c for c in pages.similar(row.to_link) if pages.allowed(c, row, excluded)][:pages.pool_k]
        target = pages.pick(cands, row, rng) if cands else None
        if target is not None:
            rows.append(row._asdict())
            targets.append((target, ''))
    return _replace_target(rows, targets, 'similar')


@strategy('parent_child', 'related_topic')
def parent_child(pos, pages: SitePages, rng, n):
    """Target replaced with an ancestor or descendant page of it (the overview page where a specific page existed, or
    the reverse), in the shares of the real ones: PARENT_CHILD_UP of them an ancestor, the rest a descendant (each side
    has its quota, because most targets have no page below them), and 1 level apart with probability
    PARENT_CHILD_ONE_LEVEL, else 2. A link is used for a side whose quota is open and that has a page at the drawn
    distance; the page is picked among those. Only the parent/child exclusion of the other strategies is lifted: the
    same-anchor exclusion stays"""
    quota = {'down': n - int(round(n * PARENT_CHILD_UP))}
    quota['up'] = n - quota['down']
    rows, targets = [], []
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if not any(quota.values()):
            break
        level = 1 if rng.random() < PARENT_CHILD_ONE_LEVEL else 2
        excluded = pages.excluded(row)
        for side in ('down', 'up'):     # the rarer side first, while its quota is open
            if not quota[side]:
                continue
            if side == 'up':
                above = pages.ancestors(row.to_link, levels=level)
                pool = above[level - 1:level] if len(above) >= level else []
            else:
                pool = pages.descendants(row.to_link, levels=level, only_last=True)
            cands = [c for c in pool if c not in excluded]
            target = pages.pick(cands, row, rng) if cands else None
            if target is not None:
                rows.append(row._asdict())
                targets.append((target, ''))
                quota[side] -= 1
                break
    return _replace_target(rows, targets, 'parent_child')


@strategy('fragment', 'wrong_section')
def fragment(pos, pages: SitePages, rng, n):
    """Right page, wrong section: the #fragment is replaced with another heading of the same target page"""
    pos = pos[pos.to_fragment != '']
    rows, targets = [], []
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if len(rows) >= n:
            break
        frags = pages.fragments.get(row.to_link, [])
        if row.to_fragment not in {f for f, _ in frags}:
            continue
        valid = pages.valid_sections.get(row.anchor.lower(), set()) if pages.anchor_is_specific(row) else set()
        cands = [f for f, _ in frags if f != row.to_fragment and (row.to_link, f) not in valid]
        section = pages.pick(cands, row, rng, kind='section') if cands else None
        if section is not None:
            rows.append(row._asdict())
            targets.append((row.to_link, section))
    return _replace_target(rows, targets, 'fragment')


@strategy('near_name')
def near_name(pos, pages: SitePages, rng, n):
    """Target replaced with a page whose title is spelled like the right one (ex. replace() for replaceAll())"""
    rows, targets = [], []
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if len(rows) >= n:
            break
        excluded = pages.excluded(row)
        if pages.pick_mode == 'plausible':
            # the right target's folder and the pages spelled most like it, close to it in the site tree
            pool = list(dict.fromkeys(pages.siblings(row.to_link) + pages.near_names(row.to_link)[:pages.pool_k]))
            close = [c for c in pool if tree_distance(c, row.to_link) <= NEAR_MAX_STEPS]
            cands = [c for c in close or pages.near_names(row.to_link)[:pages.pool_k] if pages.allowed(c, row, excluded)]
            target = pages.pick(cands, row, rng) if cands else None
            if target is not None:
                rows.append(row._asdict())
                targets.append((target, ''))
            continue
        near = pages.pick_mode == 'near' and pages.siblings(row.to_link)
        source = pages.siblings(row.to_link) if near else pages.near_names(row.to_link)
        cands = [c for c in source if pages.allowed(c, row, excluded)][:None if near else pages.pool_k]
        target = pages.pick(cands, row, rng, by='name') if cands else None
        if target is not None:
            rows.append(row._asdict())
            targets.append((target, ''))
    return _replace_target(rows, targets, 'near_name')


@strategy('namesake')
def namesake(pos, pages: SitePages, rng, n):
    """Target replaced with a page of the same name in another folder (ex. the Document keyup event for the Element
    one, the SVG text-rendering attribute for the CSS property)"""
    rows, targets = [], []
    # pick='plausible': NAMESAKE_ALIKE of them with a title spelled like the right one, the rest not (a quota each)
    quota = _quota(n, NAMESAKE_ALIKE) if pages.pick_mode == 'plausible' else None
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if len(rows) >= n:
            break
        excluded = pages.excluded(row)
        cands = [c for c in pages.namesakes(row.to_link) if pages.allowed(c, row, excluded)]
        if quota is not None and cands:
            alike = pages.title_similarity(cands, row.to_link) >= NAMESAKE_ALIKE_TITLE
            cands, side = _side(quota, [c for c, a in zip(cands, alike) if a], [c for c, a in zip(cands, alike) if not a])
        target = pages.pick(cands, row, rng, by='name') if cands else None
        if target is not None:
            rows.append(row._asdict())
            targets.append((target, ''))
            if quota is not None:
                quota[side] -= 1
    return _replace_target(rows, targets, 'namesake')


@strategy('copy_paste')
def copy_paste(pos, pages: SitePages, rng, n):
    """Target replaced with the target of another link on the same page, under the same heading if there is one:
    a link copied from a neighbour whose target was not changed (ex. the slider role for tablist and toolbar)"""
    rows, targets = [], []
    # pick='plausible': COPY_PASTE_SAME_FOLDER of them copy a link to a page in the right target's folder (a list of
    # similar items, the line above copied), the rest a link elsewhere (a quota each)
    quota = _quota(n, COPY_PASTE_SAME_FOLDER) if pages.pick_mode == 'plausible' else None
    for row in pos.sample(frac=1, random_state=rng.integers(1 << 31)).itertuples(index=False):
        if len(rows) >= n:
            break
        excluded = pages.excluded(row)
        cands = {(t, f, h == row.heading) for t, f, h in pages.page_links.get(row.from_link, [])
                 if pages.allowed(t, row, excluded)}
        if quota is not None and cands:
            folder = posixpath.dirname(row.to_link)
            cands, side = _side(quota, {c for c in cands if posixpath.dirname(c[0]) == folder},
                                {c for c in cands if posixpath.dirname(c[0]) != folder})
        cands = sorted(c for c in cands if c[2]) or sorted(cands)
        picked = pages.pick(cands, row, rng, kind='link', by='name') if cands else None
        if picked is not None:
            t, f, _ = picked
            rows.append(row._asdict())
            targets.append((t, f))
            if quota is not None:
                quota[side] -= 1
    return _replace_target(rows, targets, 'copy_paste')


def _quota(n, share):
    """Quotas of n mislinks for the two sides of a strategy: `share` of them 'close' (like the right target), the
    rest 'other'"""
    close = int(round(n * share))
    return {'close': close, 'other': n - close}


def _side(quota, close, other):
    """The candidates of the side to use for a link: 'close' while its quota is open and the link has some, else
    'other' on the same terms; no candidates (the link is skipped) when neither fits"""
    if quota['close'] and close:
        return close, 'close'
    if quota['other'] and other:
        return other, 'other'
    return [], None


def generate_mislinks(pos: pd.DataFrame, pages: SitePages, ratio=1.0, weights=None, seed=0, pick='random') -> pd.DataFrame:
    """Generates about ratio * len(pos) mislinks from the positives of one site and split; pick: how the wrong target
    is chosen (PICKS, see the module docstring)"""
    if pick not in PICKS:
        raise ValueError(f'unknown pick {pick!r}, expected one of {PICKS}')
    pages.pick_mode, pages.pool_k = pick, SIMILAR_TOP_K if pick == 'random' else FIT_POOL_K
    weights = weights or (PLAUSIBLE_WEIGHTS if pick == 'plausible' else DEFAULT_WEIGHTS)
    total = sum(weights.values())
    rng = np.random.default_rng(seed)
    generated = []
    for name, weight in weights.items():
        n = int(round(ratio * len(pos) * weight / total))
        if n > 0:
            generated.append(STRATEGIES[name](pos, pages, rng, n))
    generated = [g for g in generated if not g.empty]
    if not generated:
        return pd.DataFrame(columns=list(pos.columns) + ['orig_to_link', 'orig_to_fragment', 'neg_type'])
    out = pd.concat(generated, ignore_index=True)
    if pick == 'plausible':
        out = match_stub_rate(out, pos, pages, rng)
    return out


def match_stub_rate(gen: pd.DataFrame, pos: pd.DataFrame, pages: SitePages, rng) -> pd.DataFrame:
    """Drops generated mislinks to stub pages until they point to stubs as often as the correct links do (a stub has
    nothing to compare with the link, so an excess of them would mark a mislink by itself)"""
    rate = float(np.mean([pages.is_stub.get(p, False) for p in pos.to_link])) if len(pos) else 0.0
    stub = gen.to_link.map(lambda p: pages.is_stub.get(p, False)).to_numpy(dtype=bool)
    keep = int(round(rate * (~stub).sum() / (1 - rate))) if rate < 1 else int(stub.sum())
    if stub.sum() <= keep:
        return gen
    drop = rng.choice(np.flatnonzero(stub), int(stub.sum()) - keep, replace=False)
    return gen.drop(index=gen.index[drop]).reset_index(drop=True)
