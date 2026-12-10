"""
How much do generated mislinks look like real ones?

A classifier that can tell real mislinks from generated ones shows that the generator is off, and the features it
relies on show where. Each mislink is described by how its wrong target relates to the right one and to the
anchor/context (pair_features); real_vs_generated() trains a classifier with cross-validation on the real mislinks of
a split against generated mislinks of the same split's pages ({split}_generated.csv), sampled per site in proportion
to the real ones. A ROC-AUC near 0.5 means the classifier cannot tell them apart; a new generator can be compared
with the current one on the same check.

Which real mislinks to compare with is a choice of the experiment (01_data_preprocessing.ipynb: validation only at
first, then validation and test, decision of 1 November 2026).

A generator that picks wrong targets by how well they fit the link (negatives.py, pick='fit') pushes up FIT_FEATURES
by construction, so the check is also run without them (drop=FIT_FEATURES): the other features were not targeted.
"""
import posixpath
from difflib import SequenceMatcher

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = {
    'same_page': 'wrong target is the right page (wrong section)',
    'slug_ratio': 'spelling similarity of the last path segments of the wrong and right targets',
    'tree_dist': 'steps between the wrong and right targets in the site tree',
    'title_ratio': 'spelling similarity of the wrong and right titles',
    'text_sim': 'TF-IDF similarity of the wrong and right title + summary',
    'anchor_wrong_title': 'how much the anchor looks like the wrong title (character n-grams)',
    'anchor_right_title': 'how much the anchor looks like the right title',
    'anchor_gap': 'anchor_right_title - anchor_wrong_title',
    'context_wrong_text': 'TF-IDF similarity of anchor + context and the wrong title + summary',
    'context_right_text': 'same with the right title + summary',
    'context_gap': 'context_right_text - context_wrong_text',
    'anchor_words': 'words in the anchor',
}
# features that measure how well the wrong target fits the link (what pick='fit' chooses by)
FIT_FEATURES = ('anchor_wrong_title', 'anchor_gap', 'context_wrong_text', 'context_gap')


def _ratio(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def _tree_dist(a, b):
    a, b = [s for s in a.split('/') if s], [s for s in b.split('/') if s]
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return len(a) + len(b) - 2 * n


def _cos(vec, a, b):
    return np.asarray(vec.transform(a).multiply(vec.transform(b)).sum(axis=1)).ravel()


def pair_features(df: pd.DataFrame, pages: pd.DataFrame) -> pd.DataFrame:
    """FEATURES of the mislinks of one site (to_link wrong, orig_to_link right)"""
    info = pages.set_index('path')
    chars = TfidfVectorizer(analyzer='char_wb', ngram_range=(2, 4)).fit(pages.title)
    words = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words='english').fit(pages.title + '. ' + pages.summary)
    w_title = df.to_title.tolist()
    r_title = [info.title.get(p, '') for p in df.orig_to_link]
    w_text = (df.to_title + '. ' + df.to_summary).tolist()
    r_text = [info.title.get(p, '') + '. ' + info.summary.get(p, '') for p in df.orig_to_link]
    query = (df.anchor + ' ' + df.context).tolist()
    f = pd.DataFrame(index=df.index)
    f['same_page'] = (df.to_link == df.orig_to_link).astype(int)
    f['slug_ratio'] = [_ratio(posixpath.basename(a), posixpath.basename(b)) for a, b in zip(df.to_link, df.orig_to_link)]
    f['tree_dist'] = [_tree_dist(a, b) for a, b in zip(df.to_link, df.orig_to_link)]
    f['title_ratio'] = [_ratio(a, b) for a, b in zip(w_title, r_title)]
    f['text_sim'] = _cos(words, w_text, r_text)
    f['anchor_wrong_title'] = _cos(chars, df.anchor, w_title)
    f['anchor_right_title'] = _cos(chars, df.anchor, r_title)
    f['anchor_gap'] = f.anchor_right_title - f.anchor_wrong_title
    f['context_wrong_text'] = _cos(words, query, w_text)
    f['context_right_text'] = _cos(words, query, r_text)
    f['context_gap'] = f.context_right_text - f.context_wrong_text
    f['anchor_words'] = df.anchor.str.split().str.len()
    return f


def sample_generated(real: pd.DataFrame, generated: pd.DataFrame, per_real=10, seed=0) -> pd.DataFrame:
    """per_real generated mislinks per real one, per site (so that site differences are not what the check finds)"""
    return pd.concat([g.sample(min(len(g), per_real * int((real.site == s).sum())), random_state=seed)
                      for s, g in generated.groupby('site') if (real.site == s).any()])


def real_vs_generated(real: pd.DataFrame, generated: pd.DataFrame, pages: dict, per_real=10, seed=0, repeats=20,
                      drop=()):
    """Cross-validated ROC-AUC of telling real from generated mislinks (without the features in drop), and
    per-feature differences. pages: {site: pages DataFrame}. Returns (scores, features table, data with features and
    is_real)"""
    gen = sample_generated(real, generated, per_real, seed)
    df = pd.concat([real.assign(is_real=1), gen.assign(is_real=0)], ignore_index=True)
    X = pd.concat([pair_features(d, pages[s]) for s, d in df.groupby('site')]).loc[df.index]
    y = df.is_real.to_numpy()
    # the copies of one real mistake (same anchor, wrong and right target, ex. one fix made on 3 pages) stay in one
    # fold, so the classifier is not tested on a copy of what it was trained on
    key = df.anchor.str.lower().str.strip() + '|' + df.to_link + '#' + df.to_fragment + '|' + df.orig_to_link + '#' + df.orig_to_fragment
    groups = np.where(y == 1, pd.factorize(key)[0], -1 - np.arange(len(df)))
    models = {'logistic': make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=0.5)),
              'boosting': HistGradientBoostingClassifier(max_depth=3, max_iter=150, learning_rate=0.05)}
    scores = {}
    for name, clf in models.items():
        s = np.concatenate([cross_val_score(clf, X.drop(columns=list(drop)), y, groups=groups, scoring='roc_auc',
                                            cv=StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed + r))
                            for r in range(repeats)])
        scores[name] = {'roc_auc': round(s.mean(), 3), 'p5': round(np.percentile(s, 5), 3),
                        'p95': round(np.percentile(s, 95), 3)}
    table = pd.DataFrame([{'feature': c, 'real_median': X[c][y == 1].median(),
                           'generated_median': X[c][y == 0].median(),
                           'auc': roc_auc_score(y, X[c]), 'meaning': FEATURES[c]} for c in X.columns])
    table = table.sort_values('auc', key=lambda s: -abs(s - 0.5)).round(3).reset_index(drop=True)
    return scores, table, pd.concat([df, X], axis=1)
