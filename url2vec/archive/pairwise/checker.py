"""
Using a fine-tuned model to check links

    from url2vec.archive.pairwise.checker import MislinkChecker
    checker = MislinkChecker('./models/nli-deberta-v3-xsmall_page_full')
    checker.score([{'anchor': 'Pods', 'context': 'Learn about Pods first.', 'context_start': 12, 'context_end': 16,
                    'from_link': '/docs/tutorials/x', 'from_title': 'X', 'heading': 'Before you begin',
                    'to_link': '/docs/concepts/services-networking/service', 'to_title': 'Service', 'to_summary': '...'}])

A link record has the columns of data/processed/*.csv (missing ones are treated as empty); the easiest way to get
them for a whole site is url2vec.collect + url2vec.preprocess.attach_pages, as check_site does. context is the
whole block containing the link; without context_start/context_end the anchor is looked up in it. Models trained on
the window level cut it with their own tokenizer, to the window size they were trained with.
"""
import json

import numpy as np
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from . import collect, preprocess
from .nli import WINDOW_TOKENS, add_token_window
from .sites import scrape_params
from .preprocess import TYPE_CLASSES
from .train import device_name, predict_probs, predicted_types, type_probs

LINK_FIELDS = ('anchor', 'context', 'context_start', 'context_end', 'from_link', 'from_title', 'from_summary',
               'heading', 'to_link', 'to_fragment', 'to_title', 'to_summary', 'to_section')


class MislinkChecker:
    def __init__(self, model_dir, device=None):
        with open(f'{model_dir}/url2vec.json') as f:
            self.cfg = json.load(f)
        self.tokenizer = AutoTokenizer.from_pretrained(model_dir)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_dir).to(device or device_name())
        self.threshold = self.cfg['threshold']

    def probs(self, links) -> np.ndarray:
        """Probability of every class of TYPE_CLASSES (correct, then the mismatch types) for each link record"""
        df = pd.DataFrame(links)
        for col in LINK_FIELDS:
            if col not in df:
                df[col] = -1 if col in ('context_start', 'context_end') else ''
        df = add_token_window(df.fillna(''), self.tokenizer, self.cfg.get('window_tokens', WINDOW_TOKENS))
        out = predict_probs(self.model, self.tokenizer, df, self.cfg['context'], self.cfg['target'],
                            self.cfg['max_length'], markup=self.cfg.get('markup', 'text'))
        return type_probs(out, self.cfg['type_ids'])

    def score(self, links) -> np.ndarray:
        """Mislink score (0-1) of each link record: 1 - P(correct)"""
        return 1 - self.probs(links)[:, 0]

    def flag(self, links) -> pd.DataFrame:
        """Link records with their score, whether they pass the threshold, the most likely mismatch type and the
        probability of every class, sorted from most to least suspicious"""
        df = pd.DataFrame(links)
        probs = self.probs(links)
        df['score'] = 1 - probs[:, 0]
        df['mislink'] = df.score >= self.threshold
        df['mismatch_type'] = predicted_types(df.score, self.threshold, probs)
        for i, t in enumerate(TYPE_CLASSES):
            df[f'p_{t}'] = probs[:, i]
        return df.sort_values('score', ascending=False)


def check_site(model_dir, site) -> pd.DataFrame:
    """Scrapes a site in SITES and scores every working link (broken links are left to a link checker), most
    suspicious first. Links to a redirect stub are not scored (the stub says nothing about the page the author
    meant): they are flagged for review first, since checking a few extra links is better than missing a mislink"""
    links, pages = collect.all_href_in_site(**scrape_params(site))
    links = pd.DataFrame(links)
    links = links[links.target_exists].drop(columns=['href'])
    links = preprocess.attach_pages(links, pd.DataFrame(pages))
    stub = links.to_redirect_stub.astype(bool)
    with torch.no_grad():
        scored = MislinkChecker(model_dir).flag(links[~stub].to_dict('records')).assign(reason='model score')
    review = links[stub].assign(score=np.nan, mislink=True, reason='target is a redirect stub')
    return pd.concat([review, scored], ignore_index=True)
