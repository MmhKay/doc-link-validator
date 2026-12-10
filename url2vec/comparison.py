"""
The candidate-comparison model (02_model_finetuning.ipynb): the model, its inputs and its trainer

A link's prefix ([CLS] context [SEP] own target [SEP], the one-pair model's input, cut to MAX_LENGTH) and its
candidate blocks ([CLS] candidate [SEP], each cut as in the one-pair pair of the context and that candidate). The
prefix attends only to itself; each block attends to the prefix and to itself, never to another block, and every
block's positions restart right after the prefix (02, *Model structure*), so a block gets the same hidden states
whatever its slot, and the 512-position limit applies to the prefix plus one block.

DeBERTa-v3 has no absolute positions (position_biased_input = False): positions only enter through the relative
distances between tokens (query position - key position, log-bucketed), which the encoder accepts from outside
(relative_pos). Its attention code assumes one distance table for the whole batch: a table per link fails inside the
library (an expand over batch x heads). So a batch shares one layout: every prefix is padded on the left to the
longest prefix, every block on the right to the longest block. Distances are relative, so shifting a prefix to the
right changes none of them; padding is masked, so nothing attends to it.

Two ways to run it, checked to give the same hidden states (check):
    pack + encode     one sequence per link (prefix, then its blocks), the library's own encoder: the reference
    two_streams       the prefix through the library's layers once, and the blocks as rows of their own whose
                      queries attend to their link's prefix states and to themselves (block_layer). The library's
                      attention cannot take queries shorter than its keys (its position-to-content term then
                      rebuilds the distances from the keys alone), so block_layer recomputes that attention with
                      the library's weights. The trainer uses this one: a link's context is encoded once, and a
                      candidate costs only its own tokens

ComparisonModel scores the own target and every candidate checked so far, after each round of ROUND candidates: a
target's score starts as the NLI head's entailment minus contradiction (as the one-pair model's 'correct' started),
plus a correction from a small comparison layer over the targets' summary vectors (a transformer layer without
positions, so the order of the candidates says nothing; its output starts at zero). The softmax over the targets
checked so far gives P(own) and P(candidate i). Training (02, *Task and labels*): the loss is the cross-entropy of
the right answer (own for a correct link, the fix for a mislink) at every round where it is known (a mislink only
from the round of its fix), averaged per link.

    python -m url2vec.comparison check                         # packing and the two streams on real validation links
    python -m url2vec.comparison train --run-name comparison_xsmall      # models/{run}/, results/{run}/
    python -m url2vec.comparison bench                         # speed and memory per batch size (for the GPU run)
    python -m url2vec.comparison baseline                      # the second baseline on the same candidate lists
    python -m url2vec.comparison compare comparison_xsmall     # the main comparison on validation (02, *Metrics*)
    python -m url2vec.comparison lexical                       # a word-similarity baseline on the same lists
    python -m url2vec.comparison test                          # the one look at test (thresholds from validation)
    python -m url2vec.comparison train --max-train-links 500 --max-eval-links 400 --epochs 0.1 --run-name smoke_x
"""
import contextlib
import json
import math
import os

import numpy as np
import pandas as pd
import torch
from transformers.models.deberta_v2.modeling_deberta_v2 import make_log_bucket_position

BASE_MODEL = 'cross-encoder/nli-deberta-v3-xsmall'


def block_tokens(tokenizer, text: str, max_length: int) -> list:
    """A candidate block: [CLS] text [SEP]"""
    ids = tokenizer(text, add_special_tokens=False, truncation=True, max_length=max_length - 2)['input_ids']
    return [tokenizer.cls_token_id] + ids + [tokenizer.sep_token_id]


def pack(prefixes: list, blocks: list, pad_id: int) -> dict:
    """One batch of rounds (prefixes: token lists, blocks: per link a list of token lists, the same number of blocks for
    every link) in a shared layout: prefix padded on the left to Lp, block j right-padded in [Lp + j*Lc, Lp + (j+1)*Lc).
    Returns input_ids, token_mask [B, L], mask [B, L, L], positions [L] (each block restarting at Lp), and the slices of
    the real tokens of every prefix and block"""
    k = len(blocks[0])
    if any(len(b) != k for b in blocks):
        raise ValueError('every link of a batch needs the same number of blocks')
    lp = max(map(len, prefixes))
    lc = max((len(c) for b in blocks for c in b), default=0)
    length = lp + k * lc
    ids = torch.full((len(prefixes), length), pad_id)
    token_mask = torch.zeros(len(prefixes), length, dtype=torch.long)
    segment = torch.full((length,), -1)           # -1: prefix, j: block j
    positions = torch.arange(length)
    for j in range(k):
        segment[lp + j * lc: lp + (j + 1) * lc] = j
        positions[lp + j * lc: lp + (j + 1) * lc] = torch.arange(lp, lp + lc)
    spans = []
    for i, (p, bl) in enumerate(zip(prefixes, blocks)):
        ids[i, lp - len(p):lp] = torch.tensor(p)
        token_mask[i, lp - len(p):lp] = 1
        link_spans = [slice(lp - len(p), lp)]
        for j, c in enumerate(bl):
            start = lp + j * lc
            ids[i, start:start + len(c)] = torch.tensor(c)
            token_mask[i, start:start + len(c)] = 1
            link_spans.append(slice(start, start + len(c)))
        spans.append(link_spans)
    allowed = (segment[None, :] == -1) | (segment[:, None] == segment[None, :])   # [query, key]
    allowed &= ~((segment[:, None] == -1) & (segment[None, :] != -1))            # the prefix never sees a block
    mask = allowed[None].long() * token_mask[:, :, None] * token_mask[:, None, :]
    return {'input_ids': ids, 'token_mask': token_mask, 'mask': mask, 'positions': positions, 'spans': spans}


def relative_positions(deberta, positions: torch.Tensor) -> torch.Tensor:
    """The [L, L] table of bucketed distances (query - key) for the encoder, bucketed as the library does"""
    enc = deberta.encoder
    rel = positions[:, None] - positions[None, :]
    if enc.position_buckets > 0 and enc.max_relative_positions > 0:
        rel = make_log_bucket_position(rel, enc.position_buckets, enc.max_relative_positions)
    return rel.long()


def encode(deberta, packed: dict) -> torch.Tensor:
    """Last hidden states [B, L, H] of a packed batch (deberta = the DebertaV2Model of the classifier)"""
    emb = deberta.embeddings(input_ids=packed['input_ids'], mask=packed['token_mask'])
    rel = relative_positions(deberta, packed['positions'].to(emb.device))
    return deberta.encoder(emb, packed['mask'], relative_pos=rel, output_hidden_states=False).last_hidden_state


def bucket(deberta, rel: torch.Tensor) -> torch.Tensor:
    """Distances bucketed as the library does"""
    enc = deberta.encoder
    if enc.position_buckets > 0 and enc.max_relative_positions > 0:
        rel = make_log_bucket_position(rel, enc.position_buckets, enc.max_relative_positions)
    return rel.long()


def position_index(deberta, lp, lc, device):
    """Which rows of the 2 x span table of relative positions the block queries use: (index c2p [Lc, Lp + Lc], its
    first row, index p2c [Lp + Lc, Lc], its first row), each shifted to start at 0, so that a layer gathers only the
    distances of the layout. Built on the CPU from the layout alone (no GPU sync)"""
    span = deberta.encoder.layer[0].attention.self.pos_ebd_size
    pos_b, pos_k = torch.arange(lp, lp + lc), torch.arange(lp + lc)
    c2p = torch.clamp(bucket(deberta, pos_b[:, None] - pos_k[None, :]) + span, 0, span * 2 - 1)
    p2c = torch.clamp(-bucket(deberta, pos_k[:, None] - pos_b[None, :]) + span, 0, span * 2 - 1)
    out = []
    for index in (c2p, p2c):
        lo, hi = int(index.min()), int(index.max()) + 1
        out += [(index - lo).to(device), (lo, hi)]
    return tuple(out)


def block_layer(layer, hb, hp, block_link, mask, positions, rel_embeddings):
    """One DeBERTa layer for block rows: hb [N, Lc, H] (the blocks' states), hp [B, Lp, H] (the prefixes' states
    before this layer; block_link [N] is a block's link), mask [N, 1, Lc, Lp + Lc], positions from position_index. The library's DisentangledSelfAttention with its own weights, written for queries
    (the block's tokens) shorter than keys (prefix, then block). What depends only on the prefix (its keys and values,
    their position-to-content term) is computed once per link"""
    att = layer.attention.self
    heads, n, lp = att.num_attention_heads, hb.size(0), hp.size(1)
    split = lambda x: x.view(*x.shape[:-1], heads, -1).transpose(-3, -2)               # [.., heads, L, d]
    q, kb, vb = split(att.query_proj(hb)), split(att.key_proj(hb)), split(att.value_proj(hb))
    kp, vp = split(att.key_proj(hp)), split(att.value_proj(hp))                         # [B, heads, Lp, d]
    scale = math.sqrt(q.size(-1) * (1 + len(att.pos_att_type)))
    span = att.pos_ebd_size
    rel = att.pos_dropout(rel_embeddings)[:span * 2].unsqueeze(0)
    pos_q, pos_k = split(att.query_proj(rel)), split(att.key_proj(rel))                 # [1, heads, 2 span, d]
    kp_b = kp[block_link]
    scores = torch.cat([q @ kp_b.transpose(-1, -2), q @ kb.transpose(-1, -2)], dim=-1)  # [N, heads, Lc, Lp + Lc]
    c2p_index, (c2p_lo, c2p_hi), p2c_index, (p2c_lo, p2c_hi) = positions
    if 'c2p' in att.pos_att_type:                     # query content -> key position
        table = pos_k[..., c2p_lo:c2p_hi, :]
        scores = scores + torch.gather(q @ table.transpose(-1, -2), -1, c2p_index.expand(n, heads, *c2p_index.shape))
    if 'p2c' in att.pos_att_type:                     # key content -> query position (the library's -r_pos)
        table = pos_q[..., p2c_lo:p2c_hi, :]
        ip, ib = p2c_index[:lp], p2c_index[lp:]
        p2c_p = torch.gather(kp @ table.transpose(-1, -2), -1, ip.expand(kp.size(0), heads, *ip.shape))
        p2c_b = torch.gather(kb @ table.transpose(-1, -2), -1, ib.expand(n, heads, *ib.shape))
        scores = scores + torch.cat([p2c_p[block_link], p2c_b], dim=-2).transpose(-1, -2)
    scores = (scores / scale).masked_fill(~mask.bool(), torch.finfo(scores.dtype).min)
    probs = att.dropout(torch.softmax(scores, dim=-1))
    context = probs[..., :lp] @ vp[block_link] + probs[..., lp:] @ vb
    context = context.transpose(1, 2).reshape(n, hb.size(1), -1)
    attention = layer.attention.output(context, hb)
    return layer.output(layer.intermediate(attention), attention)


def two_streams(deberta, prefix_ids, prefix_mask, block_ids, block_mask, block_link, checkpointing=False):
    """Last hidden states of the prefixes [B, Lp, H] (padded on the left) and of the blocks [N, Lc, H] (padded on the
    right; block_link [N]: the link of each block). Same as pack + encode (check), without encoding a link's context
    once per block. checkpointing: recompute each layer in the backward pass instead of keeping its activations"""
    from torch.utils.checkpoint import checkpoint
    enc = deberta.encoder
    if enc.conv is not None:
        raise NotImplementedError('a DeBERTa with a convolution layer')
    hp = deberta.embeddings(input_ids=prefix_ids, mask=prefix_mask)
    hb = deberta.embeddings(input_ids=block_ids, mask=block_mask)
    lp, lc = prefix_ids.size(1), block_ids.size(1)
    device = hp.device
    pos_p = torch.arange(lp, device=device)
    rel_p = bucket(deberta, pos_p[:, None] - pos_p[None, :])
    positions = position_index(deberta, lp, lc, device)
    mask_p = (prefix_mask[:, :, None] * prefix_mask[:, None, :])[:, None]
    keys_valid = torch.cat([prefix_mask[block_link], block_mask], dim=1)
    mask_b = (block_mask[:, :, None] * keys_valid[:, None, :])[:, None]
    rel_embeddings = enc.get_rel_embedding()

    def step(layer, hp, hb, rel_embeddings):
        if len(block_link):                                   # a batch whose links have no candidates has no blocks
            hb = block_layer(layer, hb, hp, block_link, mask_b, positions, rel_embeddings)
        return layer(hp, mask_p, relative_pos=rel_p, rel_embeddings=rel_embeddings)[0], hb

    for layer in enc.layer:
        if checkpointing and torch.is_grad_enabled():
            hp, hb = checkpoint(step, layer, hp, hb, rel_embeddings, use_reentrant=False)
        else:
            hp, hb = step(layer, hp, hb, rel_embeddings)
    return hp, hb


def check(n_mislinks=6, n_correct=10, seed=0) -> dict:
    """Restarting positions on real validation links with their first round (3 candidate pages), CPU float32. The
    largest absolute difference, over every number of the last hidden states (every token, every dimension) of every
    link, between:
        1. a block in the packed round and the same block encoded alone after the prefix, with natural positions and
           the library's own distances
        2. a block and the same block after the round is shuffled
        3. the prefix with 3 blocks and with 1; and the prefix and the library's normal forward pass of it alone
        4. a padded batch of all links and each link packed alone
        5. the two streams (two_streams, the trainer's) and the packed batch, for the prefixes and every block
    Values are compared with the typical size of a hidden-state number (mean absolute value)"""
    import pandas as pd
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    from . import candidates, nli, preprocess

    torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(BASE_MODEL)
    deberta = AutoModelForSequenceClassification.from_pretrained(BASE_MODEL).eval().deberta
    val = pd.read_csv('data/processed_plausible/val.csv', keep_default_na=False)
    rounds = candidates.load_rounds('val', val)
    sample = pd.concat([val[val.label == 1].sample(n_mislinks, random_state=seed),
                        val[val.label == 0].sample(n_correct, random_state=seed)])
    pages = {s: preprocess.load_pages(s) for s in sample.site.unique()}
    prefixes, blocks = [], []
    for i, r in sample.iterrows():
        cands = rounds.loc[i, 'pages'][:3]
        if len(cands) < 3:
            continue
        desc = candidates.with_targets(sample.loc[[i] * 3], [(c, '') for c in cands], pages[r.site])
        prefixes.append(tok(nli.premise(r, 'page'), nli.hypothesis(r, 'full'), truncation='only_first',
                            max_length=300)['input_ids'])
        blocks.append([block_tokens(tok, nli.hypothesis(d, 'full'), 62) for _, d in desc.iterrows()])

    def one(prefix, bl):
        packed = pack([prefix], [bl], tok.pad_token_id)
        h = encode(deberta, packed)[0]
        return [h[s] for s in packed['spans'][0]]

    def alone(prefix, block):
        """prefix + one block in plain order, distances built by the library (relative_pos=None)"""
        ids = torch.tensor([prefix + block])
        n, p = ids.shape[1], len(prefix)
        mask = torch.zeros(1, n, n, dtype=torch.long)
        mask[0, :p, :p] = 1
        mask[0, p:, :] = 1
        emb = deberta.embeddings(input_ids=ids, mask=torch.ones_like(ids))
        h = deberta.encoder(emb, mask, output_hidden_states=False).last_hidden_state[0]
        return h[:p], h[p:]

    def diff(a, b):
        return (a - b).abs().max().item()

    worst = dict.fromkeys(['1 block vs alone', '2 shuffled', '3 prefix with 3 vs 1 block', '3 prefix vs library',
                           '4 batch vs one link', '5 two streams vs packed'], 0.0)
    size = []
    with torch.no_grad():
        for prefix, bl in zip(prefixes, blocks):
            hp, *hb = one(prefix, bl)
            size.append(torch.cat([hp, *hb]).abs().mean().item())
            for c, h in zip(bl, hb):
                p_alone, c_alone = alone(prefix, c)
                worst['1 block vs alone'] = max(worst['1 block vs alone'], diff(h, c_alone))
                worst['3 prefix with 3 vs 1 block'] = max(worst['3 prefix with 3 vs 1 block'], diff(hp, p_alone))
            order = [2, 0, 1]
            _, *hb2 = one(prefix, [bl[j] for j in order])
            worst['2 shuffled'] = max(worst['2 shuffled'], *[diff(hb2[k], hb[j]) for k, j in enumerate(order)])
            ids = torch.tensor([prefix])
            lib = deberta(input_ids=ids, attention_mask=torch.ones_like(ids)).last_hidden_state[0]
            worst['3 prefix vs library'] = max(worst['3 prefix vs library'], diff(hp, lib))
        packed = pack(prefixes, blocks, tok.pad_token_id)
        h = encode(deberta, packed)
        for i, (prefix, bl) in enumerate(zip(prefixes, blocks)):
            ref = one(prefix, bl)
            worst['4 batch vs one link'] = max(worst['4 batch vs one link'],
                                               *[diff(h[i][s], r) for s, r in zip(packed['spans'][i], ref)])
        # 5: the trainer's two streams on the same batch (blocks as rows of their own)
        lp = max(map(len, prefixes))
        prefix_ids = torch.full((len(prefixes), lp), tok.pad_token_id)
        prefix_mask = torch.zeros(len(prefixes), lp, dtype=torch.long)
        for i, p in enumerate(prefixes):
            prefix_ids[i, lp - len(p):], prefix_mask[i, lp - len(p):] = torch.tensor(p), 1
        rows = [(i, c) for i, bl in enumerate(blocks) for c in bl]
        lc = max(len(c) for _, c in rows)
        block_ids = torch.full((len(rows), lc), tok.pad_token_id)
        block_mask = torch.zeros(len(rows), lc, dtype=torch.long)
        for j, (_, c) in enumerate(rows):
            block_ids[j, :len(c)], block_mask[j, :len(c)] = torch.tensor(c), 1
        hp, hb = two_streams(deberta, prefix_ids, prefix_mask, block_ids, block_mask,
                             torch.tensor([i for i, _ in rows]))
        j = 0
        for i, (prefix, bl) in enumerate(zip(prefixes, blocks)):
            spans = packed['spans'][i]
            worst['5 two streams vs packed'] = max(worst['5 two streams vs packed'],
                                                   diff(hp[i, lp - len(prefix):], h[i][spans[0]]))
            for k, c in enumerate(bl):
                worst['5 two streams vs packed'] = max(worst['5 two streams vs packed'],
                                                       diff(hb[j, :len(c)], h[i][spans[k + 1]]))
                j += 1
    typical = sum(size) / len(size)
    print(f'{len(prefixes)} links (prefix {min(map(len, prefixes))}-{max(map(len, prefixes))} tokens, blocks '
          f'{min(len(c) for b in blocks for c in b)}-{max(len(c) for b in blocks for c in b)}); typical size of a '
          f'hidden-state number (mean absolute value): {typical:.3f}')
    for name, value in worst.items():
        print(f'  {name}: largest difference {value:.1e} ({value / typical:.1e} of the typical size)')
    return {'links': len(prefixes), 'typical': typical, **worst}


# ------------------------------------------------------------------------------------------------------------------
# inputs

MAX_LENGTH = 256        # the one-pair model's input length (02, *Task and labels*: the model reads what it read)
CONTEXT, TARGET = 'page', 'full'     # step-2 settings (O8)
ROUND = 3               # candidates per round (O1)
DATA_DIR = './data/processed_plausible'


class Links:
    """The token ids of a split's links: the prefix of every link and the blocks of its candidates (in the order of
    the ranked list), stored flat (int32) so that two million candidates fit in memory. target: 0 for a correct link,
    1 + the position of its fix among the candidates for a mislink, -1 for a mislink whose fix is not a candidate"""

    def __init__(self, df: pd.DataFrame, rounds: pd.DataFrame, tokenizer, chunk=50_000):
        from . import nli, preprocess
        cls, sep = tokenizer.cls_token_id, tokenizer.sep_token_id
        records = df.to_dict('records')
        premises = [nli.premise(r, CONTEXT) for r in records]
        prefixes = tokenizer(premises, [nli.hypothesis(r, TARGET) for r in records], truncation=True,
                             max_length=MAX_LENGTH)['input_ids']
        premise_len = [len(x) for x in tokenizer(premises, add_special_tokens=False)['input_ids']]
        self.prefix, self.prefix_off = self._flat(prefixes)
        self.paths = [list(p) for p in rounds.pages]
        self.n = np.array([len(p) for p in self.paths])
        self.block_start = np.concatenate([[0], np.cumsum(self.n)])
        self.target = np.array([0 if r['label'] == 0 else
                                (1 + paths.index(r['orig_to_link']) if r['orig_to_link'] in paths else -1)
                                for r, paths in zip(records, self.paths)])
        pages = {}
        for site in df.site.unique():
            t = preprocess.load_pages(site)
            pages[site] = dict(zip(t.path, zip(t.title, t.summary)))
        texts, owner = [], []
        for i, (r, paths) in enumerate(zip(records, self.paths)):
            info = pages[r['site']]
            for path in paths:
                title, summary = info.get(path, ('', ''))
                texts.append(nli.hypothesis({'anchor': r['anchor'], 'to_link': path, 'to_fragment': '',
                                             'to_title': title, 'to_summary': summary, 'to_section': ''}, TARGET))
                owner.append(i)
        blocks, self.cut = [], 0
        for start in range(0, len(texts), chunk):
            ids = tokenizer(texts[start:start + chunk], add_special_tokens=False)['input_ids']
            for j, h in enumerate(ids):
                i = owner[start + j]
                if premise_len[i] + len(h) + 3 > MAX_LENGTH:      # cut as in the one-pair pair (rare)
                    pair = tokenizer(premises[i], texts[start + j], truncation=True, max_length=MAX_LENGTH)['input_ids']
                    kept = pair[pair.index(sep) + 1:-1]
                    self.cut += len(kept) < len(h)                    # the candidate lost tokens (not only the context)
                    h = kept
                blocks.append(np.asarray([cls] + h + [sep], dtype=np.int32))
        self.block, self.block_off = self._flat(blocks)

    @staticmethod
    def _flat(seqs):
        off = np.concatenate([[0], np.cumsum([len(x) for x in seqs])]).astype(np.int64)
        flat = np.concatenate([np.asarray(x, dtype=np.int32) for x in seqs]) if len(seqs) else np.zeros(0, np.int32)
        return flat, off

    def __len__(self):
        return len(self.n)

    def prefix_ids(self, i):
        return self.prefix[self.prefix_off[i]:self.prefix_off[i + 1]]

    def block_ids(self, i, j):
        k = self.block_start[i] + j
        return self.block[self.block_off[k]:self.block_off[k + 1]]


def make_batch(links: Links, idx, pad_id: int, rng=None) -> dict:
    """Tensors for the links idx. Candidates keep their round (positions 0-2 are round 1, ...); with rng they are
    shuffled within each round (02, *Keeping the experiment valid*, rule 5). slot = a candidate's place in the batch
    (target and the answers use it)"""
    prefixes = [links.prefix_ids(i) for i in idx]
    lp = max(map(len, prefixes))
    prefix_ids = torch.full((len(idx), lp), pad_id, dtype=torch.long)
    prefix_mask = torch.zeros(len(idx), lp, dtype=torch.long)
    rows, link, slot, order_of, target = [], [], [], [], []
    for b, (i, p) in enumerate(zip(idx, prefixes)):
        prefix_ids[b, lp - len(p):], prefix_mask[b, lp - len(p):] = torch.from_numpy(p.astype(np.int64)), 1
        order = np.arange(links.n[i])
        if rng is not None:
            for start in range(0, len(order), ROUND):
                rng.shuffle(order[start:start + ROUND])
        for s, j in enumerate(order):
            rows.append(links.block_ids(i, j))
            link.append(b)
            slot.append(s)
        order_of.append(order)
        t = links.target[i]
        target.append(t if t <= 0 else 1 + int(np.flatnonzero(order == t - 1)[0]))
    lc = max((len(r) for r in rows), default=1)
    block_ids = torch.full((len(rows), lc), pad_id, dtype=torch.long)
    block_mask = torch.zeros(len(rows), lc, dtype=torch.long)
    for j, r in enumerate(rows):
        block_ids[j, :len(r)], block_mask[j, :len(r)] = torch.from_numpy(r.astype(np.int64)), 1
    return {'prefix_ids': prefix_ids, 'prefix_mask': prefix_mask, 'block_ids': block_ids, 'block_mask': block_mask,
            'block_link': torch.tensor(link, dtype=torch.long), 'block_slot': torch.tensor(slot, dtype=torch.long),
            'n': torch.tensor([links.n[i] for i in idx], dtype=torch.long),
            'target': torch.tensor(target, dtype=torch.long), 'order': order_of}


# ------------------------------------------------------------------------------------------------------------------
# model

class ComparisonModel(torch.nn.Module):
    """Scores of the own target (column 0) and of every candidate (column 1 + slot) after each round [B, R, 1 + M]:
    -inf for a candidate not checked yet. A target's score is the NLI head's entailment minus contradiction for its
    [CLS] (the prefix's for the own target, the block's for a candidate), plus the comparison layer's correction"""

    def __init__(self, base=BASE_MODEL, checkpointing=False):
        super().__init__()
        from transformers import AutoModelForSequenceClassification
        nli = AutoModelForSequenceClassification.from_pretrained(base)
        self.base, self.checkpointing = base, checkpointing
        self.deberta, self.pooler, self.dropout, self.classifier = nli.deberta, nli.pooler, nli.dropout, nli.classifier
        labels = {str(v).lower(): int(k) for k, v in nli.config.id2label.items()}
        self.entail, self.contra = labels['entailment'], labels['contradiction']
        h = nli.config.hidden_size
        self.own = torch.nn.Parameter(torch.zeros(h))           # marks the own target for the comparison layer
        self.compare = torch.nn.TransformerEncoderLayer(h, nli.config.num_attention_heads, 4 * h, dropout=0.1,
                                                        batch_first=True, norm_first=True)
        self.correction = torch.nn.Linear(h, 1)
        torch.nn.init.zeros_(self.correction.weight)
        torch.nn.init.zeros_(self.correction.bias)

    def head_parameters(self):
        """The new parameters (comparison layer); the rest start from the NLI model"""
        return [self.own, *self.compare.parameters(), *self.correction.parameters()]

    def forward(self, batch):
        hp, hb = two_streams(self.deberta, batch['prefix_ids'], batch['prefix_mask'], batch['block_ids'],
                             batch['block_mask'], batch['block_link'], self.checkpointing)
        b = hp.size(0)
        first = hp.size(1) - batch['prefix_mask'].sum(1)            # the prefix's [CLS] (padded on the left)
        vp = self.pooler(hp[torch.arange(b, device=hp.device), first].unsqueeze(1))
        vb = self.pooler(hb[:, :1])
        m = int(batch['n'].max()) if b else 0
        v = vp.new_zeros(b, 1 + m, vp.size(-1))
        v[:, 0] = vp
        v[batch['block_link'], 1 + batch['block_slot']] = vb.to(v.dtype)
        logits = self.classifier(self.dropout(v))
        base = logits[..., self.entail] - logits[..., self.contra]
        rounds = max(1, -(-m // ROUND))
        checked = torch.clamp(ROUND * torch.arange(1, rounds + 1, device=v.device)[None, :], max=batch['n'][:, None])
        cand = torch.arange(m, device=v.device)
        visible = torch.cat([torch.ones(b, rounds, 1, dtype=torch.bool, device=v.device),
                             cand[None, None, :] < checked[:, :, None]], dim=-1)          # [B, R, 1 + M]
        x = v.clone()
        x[:, 0] = x[:, 0] + self.own
        x = x[:, None].expand(b, rounds, 1 + m, -1).reshape(b * rounds, 1 + m, -1)
        u = self.compare(x, src_key_padding_mask=~visible.reshape(b * rounds, 1 + m))
        scores = base[:, None] + self.correction(u).view(b, rounds, 1 + m)
        scores = scores.float().masked_fill(~visible, float('-inf'))
        reached = torch.arange(rounds, device=v.device)[None, :] * ROUND < torch.clamp(batch['n'][:, None], min=1)
        return scores, reached


def link_loss(scores, reached, target):
    """Cross-entropy of the right answer at every round where it is known (every round reached for a correct link,
    from the round of its fix for a mislink: O11), averaged per link, then over the links that have a known round"""
    b, rounds, _ = scores.shape
    fix_round = torch.where(target > 0, (target - 1) // ROUND, 0)
    known = reached & (target >= 0)[:, None] & (torch.arange(rounds, device=scores.device)[None, :] >= fix_round[:, None])
    logp = torch.log_softmax(scores, dim=-1)
    nll = -logp.gather(-1, target.clamp(min=0)[:, None, None].expand(b, rounds, 1)).squeeze(-1)
    nll = torch.where(known, nll, torch.zeros_like(nll))
    per_link = nll.sum(1) / known.sum(1).clamp(min=1)
    keep = known.any(1)
    return per_link[keep].mean() if keep.any() else scores.sum() * 0


# ------------------------------------------------------------------------------------------------------------------
# training and scoring

def device_and_dtype():
    if torch.cuda.is_available():
        return torch.device('cuda'), (torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16)
    if torch.backends.mps.is_available():
        return torch.device('mps'), None
    return torch.device('cpu'), None


def to_device(batch, device):
    return {k: v.to(device) if torch.is_tensor(v) else v for k, v in batch.items()}


def answers(model, links: Links, pad_id, batch_links=32, seed=0) -> pd.DataFrame:
    """Every link at every round (all candidates checked, no stopping): row, round (1-based), checked, p_own, best
    (the most likely candidate checked so far) and p_best. Candidates are shuffled within rounds with a fixed seed"""
    import contextlib
    device, dtype = device_and_dtype()
    model.eval()
    rng = np.random.default_rng(seed)
    out = []
    autocast = torch.autocast('cuda', dtype=dtype) if dtype else contextlib.nullcontext()
    with torch.no_grad(), autocast:
        for start in range(0, len(links), batch_links):
            idx = list(range(start, min(start + batch_links, len(links))))
            batch = make_batch(links, idx, pad_id, rng)
            scores, reached = model(to_device(batch, device))
            probs = torch.softmax(scores, dim=-1).cpu().numpy()
            reached = reached.cpu().numpy()
            for b, i in enumerate(idx):
                for r in np.flatnonzero(reached[b]):
                    p = probs[b, r]
                    checked = min(ROUND * (r + 1), links.n[i])
                    best = 1 + int(np.argmax(p[1:1 + checked])) if checked else 0
                    out.append({'row': i, 'round': r + 1, 'checked': checked, 'p_own': float(p[0]),
                                'best': links.paths[i][batch['order'][b][best - 1]] if best else '',
                                'p_best': float(p[best]) if best else 0.0})
    return pd.DataFrame(out)


def last_round(df: pd.DataFrame, rounds: pd.DataFrame) -> pd.DataFrame:
    """One row per link of df: its answers after the last round (every candidate checked), score = 1 - P(own)"""
    last = rounds.sort_values(['row', 'round']).groupby('row').tail(1).set_index('row').reindex(range(len(df)))
    cols = ['site', 'label', 'source', 'mismatch_type', 'from_link', 'anchor', 'context', 'to_link', 'to_fragment',
            'orig_to_link', 'orig_to_fragment']
    out = df[cols].reset_index(drop=True).copy()
    # a link without candidates has no round: nothing to compare with, P(own) = 1
    last = last.fillna({'round': 0, 'checked': 0, 'p_own': 1.0, 'best': '', 'p_best': 0.0})
    out[['rounds', 'checked', 'p_own', 'best', 'p_best']] = last[['round', 'checked', 'p_own', 'best', 'p_best']].to_numpy()
    out['score'] = 1 - out.p_own.astype(float)
    out['fix_suggested'] = (out.label == 1) & (out.best == out.orig_to_link)
    return out


def detection(scored: pd.DataFrame, rate, bootstrap=0, seed=0) -> dict:
    """Metrics of the score as for the one-pair model (url2vec.archive.pairwise.train: weights to the real mislink
    rate, threshold rule, 90% intervals from the stratified cluster bootstrap)"""
    from .archive.pairwise.train import (binary_metrics, bootstrap_metrics, choose_threshold, confidence_intervals,
                                         eval_weights)
    y, w, score = scored.label.to_numpy().astype(int), eval_weights(scored, rate), scored.score.to_numpy(float)
    threshold, target_recall = choose_threshold(y, score, w)
    caught = (score >= threshold) & (y == 1) & (scored.source == 'mined').to_numpy()
    out = {'threshold': round(float(threshold), 4), 'target_recall': target_recall,
           'overall': binary_metrics(y, score, threshold, w),
           'fix_suggested': int(scored.fix_suggested.to_numpy()[caught].sum()), 'real_caught': int(caught.sum())}
    if bootstrap:
        out['intervals'] = confidence_intervals(bootstrap_metrics(scored, score, threshold, rate=rate, n=bootstrap,
                                                                  seed=seed))
    return out


def load_split(data_dir, split, rounds_dir=None, max_links=None, seed=0):
    """A split and its candidate lists (url2vec.candidates.load_rounds). max_links (quick checks): keep the real
    mislinks and their fixes, and a sample of the other links"""
    from . import candidates
    df = pd.read_csv(f'{data_dir}/{split}.csv', keep_default_na=False)
    rounds = candidates.load_rounds(split, df, rounds_dir)
    if max_links and len(df) > max_links:
        real = df.index[df.source.isin(['mined', 'mined_fix'])]
        rest = df.index.difference(real).to_series().sample(max(max_links - len(real), 0), random_state=seed)
        keep = np.sort(np.concatenate([real.to_numpy(), rest.to_numpy()]))[:max(max_links, len(real))]
        df, rounds = df.loc[keep].reset_index(drop=True), rounds.loc[keep].reset_index(drop=True)
    return df, rounds


def fingerprint(data_dir, rounds_dir, settings) -> dict:
    """What a run's results depend on: the data and candidate files, this module, the settings"""
    import glob
    import hashlib
    from . import candidates
    rounds_dir = rounds_dir or f'{candidates.CANDIDATES_DIR}/{candidates.RETRIEVER_VERSION}'
    h = hashlib.sha256()
    for path in sorted(glob.glob(f'{data_dir}/*.csv') + [f'{data_dir}/stats.json'] + glob.glob(f'{rounds_dir}/*')):
        with open(path, 'rb') as f:
            h.update(os.path.basename(path).encode() + f.read())
    code = hashlib.sha256(open(__file__, 'rb').read()).hexdigest()[:12]
    return {'data': h.hexdigest()[:12], 'code': code, 'settings': settings}


def train(run_name, data_dir=DATA_DIR, rounds_dir=None, base=BASE_MODEL, epochs=2.0, lr=3e-5, head_lr_scale=10.0,
          batch_links=16, grad_accum=2, checkpointing=False, weight_decay=0.01, warmup=0.06, max_train_links=None, max_eval_links=None,
          seed=0, bootstrap=1000, models_dir='./models', results_dir='./results', rerun=False, log_every=100) -> dict:
    """Trains the comparison model (settings of the one-pair model where they apply: lr, weight decay, warmup, linear
    decay, 2 epochs; a batch is batch_links x grad_accum links). The epoch with the best validation PR-AUC (every
    candidate checked) is kept. Writes models/{run}/model.pt and config.json, results/{run}/metrics.json and the
    answers of every validation link at every round (val_rounds.csv) and of the stress test (val_stress_rounds.csv).
    Test is not scored here"""
    import time
    from transformers import AutoTokenizer, get_linear_schedule_with_warmup
    from .archive.pairwise.train import mislink_rate_of
    settings = {k: v for k, v in locals().items() if k in (
        'base', 'epochs', 'lr', 'head_lr_scale', 'batch_links', 'grad_accum', 'weight_decay', 'warmup',
        'max_train_links', 'max_eval_links', 'seed')}
    out_model, out_results = f'{models_dir}/{run_name}', f'{results_dir}/{run_name}'
    fp = fingerprint(data_dir, rounds_dir, settings)
    if not rerun and os.path.exists(f'{out_results}/metrics.json'):
        with open(f'{out_results}/metrics.json') as f:
            if json.load(f).get('fingerprint') == fp:
                print(f'== {run_name}: same data, code and settings as the saved run, not trained again (--rerun)')
                return {}
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    device, dtype = device_and_dtype()
    tok = AutoTokenizer.from_pretrained(base)
    rate = mislink_rate_of(data_dir)

    start = time.perf_counter()
    train_df, train_rounds = load_split(data_dir, 'train', rounds_dir)
    val_df, val_rounds = load_split(data_dir, 'val', rounds_dir, max_eval_links, seed)
    train_links, val_links = Links(train_df, train_rounds, tok), Links(val_df, val_rounds, tok)
    # links that train: a correct link with at least one candidate, a mislink whose fix is a candidate
    usable = np.flatnonzero(((train_links.target == 0) & (train_links.n > 0)) | (train_links.target > 0))
    if max_train_links and len(usable) > max_train_links:
        usable = np.sort(rng.choice(usable, max_train_links, replace=False))
    counts = {'train_links': len(train_links), 'train_used': int(len(usable)),
              'train_mislinks_used': int((train_links.target[usable] > 0).sum()),
              'train_mislinks_without_fix': int((train_links.target == -1).sum()),
              'train_correct_without_candidates': int(((train_links.target == 0) & (train_links.n == 0)).sum()),
              'candidates_cut': train_links.cut + val_links.cut, 'val_links': len(val_links)}
    print(f'== {run_name} on {device} ({dtype}): inputs in {time.perf_counter() - start:.0f} s, {counts}', flush=True)

    model = ComparisonModel(base, checkpointing).to(device)
    head = {id(p) for p in model.head_parameters()}
    groups = {}
    for p in model.parameters():          # no weight decay for biases, norm weights and the own-target vector
        key = ('head' if id(p) in head else 'base', 0.0 if p.ndim < 2 else weight_decay)
        groups.setdefault(key, []).append(p)
    optimizer = torch.optim.AdamW([{'params': ps, 'lr': lr * (head_lr_scale if g == 'head' else 1), 'weight_decay': d}
                                   for (g, d), ps in groups.items()])
    per_epoch = -(-len(usable) // (batch_links * grad_accum))
    total = max(1, int(round(per_epoch * epochs)))
    scheduler = get_linear_schedule_with_warmup(optimizer, int(round(warmup * total)), total)

    history, best, step, epoch = [], None, 0, 0
    os.makedirs(out_model, exist_ok=True)
    os.makedirs(out_results, exist_ok=True)
    started = time.perf_counter()
    while step < total:
        epoch += 1
        model.train()
        order = rng.permutation(usable)
        batches = [order[i:i + batch_links] for i in range(0, len(order), batch_links)]
        running, seen, t0 = 0.0, 0, time.perf_counter()
        for k, idx in enumerate(batches):
            batch = to_device(make_batch(train_links, idx, tok.pad_token_id, rng), device)
            with (torch.autocast('cuda', dtype=dtype) if dtype else contextlib.nullcontext()):
                scores, reached = model(batch)
            loss = link_loss(scores, reached, batch['target'])
            (loss / grad_accum).backward()
            running, seen = running + loss.item(), seen + 1
            if (k + 1) % grad_accum == 0 or k + 1 == len(batches):
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()
                scheduler.step()
                optimizer.zero_grad(set_to_none=True)
                step += 1
                if step % log_every == 0:
                    print(f'  epoch {epoch} step {step}/{total} loss {running / seen:.4f} '
                          f'({(time.perf_counter() - t0) / seen:.2f} s per batch of {batch_links} links)', flush=True)
                    running, seen, t0 = 0.0, 0, time.perf_counter()
                if step >= total:
                    break
        val = answers(model, val_links, tok.pad_token_id, seed=seed)
        metrics = detection(last_round(val_df, val), rate)
        history.append({'epoch': epoch, 'step': step, 'minutes': round((time.perf_counter() - started) / 60, 1),
                        'val_pr_auc': metrics['overall'].get('pr_auc'), 'val_flag_rate': metrics['overall'].get('flag_rate')})
        print(f'  epoch {epoch}: {history[-1]}', flush=True)
        if best is None or (history[-1]['val_pr_auc'] or 0) > (best['val_pr_auc'] or 0):
            best = history[-1]
            torch.save(model.state_dict(), f'{out_model}/model.pt')
            val.to_csv(f'{out_results}/val_rounds.csv', index=False)
    train_minutes = round((time.perf_counter() - started) / 60, 1)

    model.load_state_dict(torch.load(f'{out_model}/model.pt', map_location=device))
    val = pd.read_csv(f'{out_results}/val_rounds.csv', keep_default_na=False)
    scored = last_round(val_df, val)
    scored.to_csv(f'{out_results}/val_scored.csv', index=False)
    stress = {}
    if not max_eval_links:          # the real validation mislinks without their fix (rows: positions in val.csv)
        from . import candidates
        stress_rounds = candidates.load_rounds('val_stress', None, rounds_dir)
        stress_df = val_df.loc[stress_rounds.row].reset_index(drop=True)
        stress_links = Links(stress_df, stress_rounds, tok)
        stress_answers = answers(model, stress_links, tok.pad_token_id, seed=seed)
        stress_answers.to_csv(f'{out_results}/val_stress_rounds.csv', index=False)
        s = last_round(stress_df, stress_answers)
        stress = {'links': len(s), 'median_p_own': round(float(s.p_own.median()), 4),
                  'median_p_best': round(float(s.p_best.median()), 4)}
    result = {'run': run_name, 'data_dir': data_dir, 'rate': rate, 'device': str(device),
              'dtype': str(dtype), 'train_minutes': train_minutes, 'counts': counts, 'history': history,
              'best_epoch': best['epoch'], 'val': detection(scored, rate, bootstrap, seed), 'stress': stress,
              'fingerprint': fp}
    with open(f'{out_model}/config.json', 'w') as f:
        json.dump({'base': base, 'max_length': MAX_LENGTH, 'context': CONTEXT, 'target': TARGET, 'round': ROUND,
                   'run': run_name}, f, indent=2)
    with open(f'{out_results}/metrics.json', 'w') as f:
        json.dump(result, f, indent=2, default=str)
    print(json.dumps({k: result[k] for k in ('best_epoch', 'train_minutes', 'history')}, indent=2))
    return result


# ------------------------------------------------------------------------------------------------------------------
# stopping, the second baseline, the main comparison (02, *Rounds and stopping* and *Metrics*)

GRID = np.round(np.arange(0.05, 1.0, 0.05), 2)      # candidate values of t1 and t2
BASELINE = 'nli-deberta-v3-xsmall_page_full_plausible'
BASELINE_SCORE = 'margin'                            # its best score on candidates (02, *Baseline*)


def round_table(n_links, rounds: pd.DataFrame) -> dict:
    """Answers per link and round as [links, 7] arrays (valid marks the rounds a link reached). A link without
    candidates gets one round with P(own) = 1"""
    width = int(rounds['round'].max()) if len(rounds) else 1
    t = {'valid': np.zeros((n_links, width), bool), 'p_own': np.ones((n_links, width)),
         'p_best': np.zeros((n_links, width)), 'checked': np.zeros((n_links, width), int),
         'best': np.full((n_links, width), '', dtype=object)}
    r, c = rounds.row.to_numpy(int), rounds['round'].to_numpy(int) - 1
    t['valid'][r, c] = True
    for k in ('p_own', 'p_best', 'checked', 'best'):
        t[k][r, c] = rounds[k].to_numpy()
    t['valid'][~t['valid'].any(1), 0] = True
    return t


def stop(t: dict, t1, t2) -> dict:
    """The stopping rule (O7): after each round, stop as correct when P(own) >= t1, as a mislink suggesting the best
    candidate when its P >= t2, else check the next round. A link that reaches its last round without stopping is
    flagged without a suggestion. score = 1 - P(own) at the round it stopped"""
    own, best = (t['p_own'] >= t1) & t['valid'], (t['p_best'] >= t2) & t['valid'] & (t['p_own'] < t1)
    last = t['valid'].shape[1] - 1 - np.argmax(t['valid'][:, ::-1], axis=1)
    stops = own | best
    at = np.where(stops.any(1), np.argmax(stops, axis=1), last)
    i = np.arange(len(at))
    suggest = best[i, at]
    return {'score': 1 - t['p_own'][i, at], 'flagged': ~own[i, at], 'suggestion': np.where(suggest, t['best'][i, at], ''),
            'checked': t['checked'][i, at], 'round': at + 1}


def choose_stopping(t: dict, y, w, grid=GRID) -> dict:
    """t1 and t2 on validation, by the one-pair model's threshold rule (archive.pairwise.train.choose_threshold): the
    pair that flags the fewest (weighted) links while catching HIGH_RECALL of the mislinks if that flags at most
    MAX_FLAG_RATE, else MIN_RECALL; ties go to fewer candidates checked (mean), then to higher t1 and lower t2"""
    from .archive.pairwise.train import HIGH_RECALL, MAX_FLAG_RATE, MIN_RECALL
    rows = []
    for t1 in grid:
        for t2 in grid:
            s = stop(t, t1, t2)
            rows.append({'t1': float(t1), 't2': float(t2), 'recall': s['flagged'][y == 1].mean(),
                         'flag_rate': (w * s['flagged']).sum() / w.sum(), 'checked': s['checked'].mean()})
    grid_df = pd.DataFrame(rows)
    for target in (HIGH_RECALL, MIN_RECALL):
        ok = grid_df[grid_df.recall >= target - 1e-9].sort_values(['flag_rate', 'checked', 't1', 't2'],
                                                                     ascending=[True, True, False, True])
        if len(ok) and (target == MIN_RECALL or ok.flag_rate.iloc[0] <= MAX_FLAG_RATE):
            return {**ok.iloc[0].to_dict(), 'target_recall': target}
    best = grid_df.sort_values(['recall', 'flag_rate'], ascending=[False, True]).iloc[0]
    return {**best.to_dict(), 'target_recall': None}     # no pair reaches MIN_RECALL: the highest recall


def score_baseline(model_dir=f'./models/{BASELINE}', data_dir=DATA_DIR, rounds_dir=None, split='val', max_links=None,
                   bootstrap=1000, seed=0, results_dir='./results') -> dict:
    """The one-pair model (an archived checkpoint, url2vec.archive.pairwise.checker) on the comparison model's
    candidate lists: P(correct) of the own target and of every candidate in the list, then own / margin / both as in
    url2vec.archive.pairwise.candidates, rows in the order of load_split. Writes results/<run>/retriever_v1_<split>.csv
    and .json (its scores on its own candidates, candidates_<split>.*, stay)"""
    import time
    from . import candidates, preprocess
    from .archive.pairwise.candidates import evaluate, link_scores
    from .archive.pairwise.checker import MislinkChecker
    from .archive.pairwise.train import mislink_rate_of
    run = os.path.basename(os.path.normpath(model_dir))
    df, rounds = load_split(data_dir, split, rounds_dir, max_links, seed)
    parts = []
    for site, d in df.groupby('site'):
        idx = [i for i in d.index for _ in rounds.at[i, 'pages']]
        targets = [(p, '') for i in d.index for p in rounds.at[i, 'pages']]
        if idx:
            parts.append(candidates.with_targets(df.loc[idx], targets, preprocess.load_pages(site)).assign(link=idx))
    pairs = pd.concat(parts, ignore_index=True)
    checker = MislinkChecker(model_dir)
    start = time.perf_counter()
    with torch.no_grad():
        own = checker.probs(df.to_dict('records'))[:, 0]
        cand = checker.probs(pairs.drop(columns='link').to_dict('records'))[:, 0]
    seconds = time.perf_counter() - start
    scored = link_scores(df, own, pairs, cand)
    rate = mislink_rate_of(data_dir)
    metrics = {'run': run, 'split': split, 'data_dir': data_dir, 'rounds_dir': rounds_dir, 'rate': rate,
               'links': len(df), 'pairs': int(len(pairs)), 'score_seconds': round(seconds, 1),
               **(evaluate(df, scored, rate, bootstrap, seed) if split != 'test' else {})}   # test: thresholds from val
    os.makedirs(f'{results_dir}/{run}', exist_ok=True)
    scored.to_csv(f'{results_dir}/{run}/retriever_v1_{split}.csv', index=False)
    with open(f'{results_dir}/{run}/retriever_v1_{split}.json', 'w') as f:
        json.dump(metrics, f, indent=2)
    print(f'== {run} on {split}: {len(df)} links, {len(pairs)} candidate pairs, {seconds / 60:.1f} min of scoring')
    return metrics


LEXICAL = 'lexical_fit'


def score_lexical(data_dir=DATA_DIR, rounds_dir=None, split='val', max_links=None, bootstrap=1000, seed=0,
                  results_dir='./results') -> dict:
    """A word-similarity baseline (02, *A word-similarity baseline*): the retriever's fit score (candidates.Retriever,
    negatives.SitePages.fit; the own target from its data row, Retriever.own_fit) on the same candidate lists.
    own = -fit of the own target, margin = best candidate's fit - own target's fit, the suggestion the best-fitting
    candidate. Writes results/lexical_fit/retriever_v1_<split>.csv and .json, as score_baseline does"""
    import time
    from . import candidates, preprocess, sites
    from .archive.pairwise.train import mislink_rate_of
    df, rounds = load_split(data_dir, split, rounds_dir, max_links, seed)
    review = pd.read_csv(candidates.REVIEW_CSV, keep_default_na=False)
    start = time.perf_counter()
    retrievers = {site: candidates.Retriever(preprocess.load_pages(site), candidates.drop_fixes(
        pd.read_csv(sites.links_csv(site), keep_default_na=False), review)) for site in df.site.unique()}
    own, best, best_fit = [], [], []
    for r, pages in zip(df.itertuples(index=False), rounds.pages):
        f = retrievers[r.site]
        own.append(f.own_fit(r))
        fits = f.site.fit(r, list(pages)) if len(pages) else np.zeros(0)
        best.append(pages[int(np.argmax(fits))] if len(pages) else '')
        best_fit.append(float(fits.max()) if len(pages) else 0.0)
    cols = ['site', 'label', 'source', 'mismatch_type', 'from_link', 'anchor', 'context', 'to_link', 'to_fragment',
            'orig_to_link', 'orig_to_fragment']
    scored = df[cols].reset_index(drop=True).assign(own_fit=own, best_candidate=best, best_fit=best_fit)
    scored['own'] = -scored.own_fit
    scored['margin'] = scored.best_fit - scored.own_fit
    scored['fix_suggested'] = (scored.label == 1) & (scored.best_candidate == scored.orig_to_link)
    rate = mislink_rate_of(data_dir)
    metrics = {'run': LEXICAL, 'split': split, 'data_dir': data_dir, 'rounds_dir': rounds_dir, 'rate': rate,
               'links': len(df), 'seconds': round(time.perf_counter() - start, 1)}
    for name in ('own', 'margin') if split != 'test' else ():      # test: thresholds from validation (score_test)
        metrics[name] = detection(scored.assign(score=scored[name]), rate, bootstrap, seed)
    os.makedirs(f'{results_dir}/{LEXICAL}', exist_ok=True)
    scored.to_csv(f'{results_dir}/{LEXICAL}/retriever_v1_{split}.csv', index=False)
    with open(f'{results_dir}/{LEXICAL}/retriever_v1_{split}.json', 'w') as f:
        json.dump(metrics, f, indent=2)
    if split != 'test':
        print(json.dumps({n: {k: metrics[n]['overall'].get(k) for k in ('pr_auc', 'recall', 'flag_rate')} |
                          {'fix': f"{metrics[n]['fix_suggested']}/{metrics[n]['real_caught']}"} for n in ('own', 'margin')}, indent=2))
    return metrics


def compare(run, baseline=BASELINE, data_dir=DATA_DIR, rounds_dir=None, n=1000, seed=0, results_dir='./results') -> dict:
    """The main comparison on validation (02, *Metrics*): the new model with the stopping rule (t1, t2 chosen here,
    choose_stopping) against the second baseline's BASELINE_SCORE at its threshold, paired on the same links and
    resamples: the differences new - baseline in flag rate and PR-AUC with 90% intervals. Also: the new model with
    every candidate checked (its threshold by the same rule), suggestions for the real mislinks caught, and the
    candidates checked. Writes results/<run>/comparison_val.json (against another baseline:
    comparison_val_vs_<baseline>.json)"""
    from .archive.pairwise.train import (CI_LEVEL, binary_metrics, choose_threshold, eval_weights, mislink_rate_of,
                                         label_weights, stratified_resamples)
    df, _ = load_split(data_dir, 'val', rounds_dir)
    rate = mislink_rate_of(data_dir)
    y, w = df.label.to_numpy().astype(int), eval_weights(df, rate)
    real = (df.source == 'mined').to_numpy()
    fix = df.orig_to_link.to_numpy()

    t = round_table(len(df), pd.read_csv(f'{results_dir}/{run}/val_rounds.csv', keep_default_na=False))
    chosen = choose_stopping(t, y, w)
    s = stop(t, chosen['t1'], chosen['t2'])
    all_checked = stop(t, 2.0, 2.0)                       # never stops early: 1 - P(own) after the last round
    t_all, _ = choose_threshold(y, all_checked['score'], w)

    base = pd.read_csv(f'{results_dir}/{baseline}/retriever_v1_val.csv', keep_default_na=False)
    key = ['site', 'label', 'from_link', 'anchor', 'to_link']
    if not base[key].astype(str).equals(df[key].reset_index(drop=True).astype(str)):
        raise ValueError(f'{baseline} was scored on other links or in another order: the resamples would not be paired')
    with open(f'{results_dir}/{baseline}/retriever_v1_val.json') as f:
        t_base = json.load(f)[BASELINE_SCORE]['threshold']
    b_score = base[BASELINE_SCORE].to_numpy(float)

    def point(flagged, score):
        m = binary_metrics(y, score, np.inf, w)
        f = binary_metrics(y, flagged.astype(float), 0.5, w)
        return {'pr_auc': m.get('pr_auc'), 'recall': f.get('recall'), 'flag_rate': f.get('flag_rate'),
                'precision': f.get('precision')}

    setups = {'new (stopping)': (s['flagged'], s['score']),
              'new (every candidate)': (all_checked['score'] >= t_all, all_checked['score']),
              f'baseline ({BASELINE_SCORE})': (b_score >= t_base, b_score)}
    caught = s['flagged'] & real
    out = {'run': run, 'baseline': baseline, 'rate': rate, 'links': len(df), 'real_mislinks': int(real.sum()),
           'stopping': chosen, 'threshold_every_candidate': round(float(t_all), 4), 'threshold_baseline': t_base,
           'setups': {k: point(*v) for k, v in setups.items()},
           'suggestions_of_caught': {'caught': int(caught.sum()),
                                     'right_fix': int((caught & (s['suggestion'] == fix)).sum()),
                                     'none': int((caught & (s['suggestion'] == '')).sum()),
                                     'wrong_fix': int((caught & (s['suggestion'] != '') & (s['suggestion'] != fix)).sum())},
           'checked': {'mean': round(float(s['checked'].mean()), 2), 'p90': float(np.percentile(s['checked'], 90)),
                       'every_candidate_mean': round(float(all_checked['checked'].mean()), 2)}}

    samples = {k: [] for k in setups}
    for idx in stratified_resamples(df, n, seed):
        ww = label_weights(y[idx], rate)
        for k, (flagged, score) in setups.items():
            m = binary_metrics(y[idx], score[idx], np.inf, ww)
            f = binary_metrics(y[idx], flagged[idx].astype(float), 0.5, ww)
            samples[k].append((m.get('pr_auc', np.nan), f.get('flag_rate', np.nan)))
    samples = {k: np.array(v, dtype=float) for k, v in samples.items()}
    low, high = (1 - CI_LEVEL) / 2 * 100, (1 + CI_LEVEL) / 2 * 100
    b = samples[f'baseline ({BASELINE_SCORE})']
    out['vs_baseline'] = {}
    for k in ('new (stopping)', 'new (every candidate)'):
        out['vs_baseline'][k] = {}
        for j, metric in enumerate(('pr_auc', 'flag_rate')):
            d = samples[k][:, j] - b[:, j]
            out['vs_baseline'][k][metric] = {'difference': round(float(np.nanmean(d)), 4),
                                             'ci_low': round(float(np.nanpercentile(d, low)), 4),
                                             'ci_high': round(float(np.nanpercentile(d, high)), 4)}
    main = out['vs_baseline']['new (stopping)']
    # only at the same recall target: a stopping rule that misses it flags fewer links by catching fewer mislinks
    out['better'] = bool(chosen['target_recall'] is not None and main['flag_rate']['ci_high'] < 0
                         and main['pr_auc']['ci_high'] >= 0)
    name = 'comparison_val.json' if baseline == BASELINE else f'comparison_val_vs_{baseline}.json'
    with open(f'{results_dir}/{run}/{name}', 'w') as f:
        json.dump(out, f, indent=2, default=float)
    print(json.dumps(out, indent=2, default=float))
    return out


def score_test(run='comparison_xsmall', baseline=BASELINE, data_dir=DATA_DIR, rounds_dir=None, split='test',
               max_links=None, n=1000, seed=0, models_dir='./models', results_dir='./results', out_dir=None) -> dict:
    """The one look at test (02, *Order of work* 8). The new model, the second baseline and word similarity are scored
    on test, each flagged with what was chosen on validation, unchanged: the new model's threshold with every candidate
    checked (the setup taken to test) and its t1, t2; the baselines' `margin` thresholds. Paired differences against
    both baselines on the same test resamples (90% intervals). Writes test_rounds.csv and comparison_test.json to
    results/<run>/ (out_dir: elsewhere; split and max_links only to check the code on validation, never on test)"""
    from transformers import AutoTokenizer
    from .archive.pairwise.train import (CI_LEVEL, binary_metrics, choose_threshold, eval_weights, label_weights,
                                         mislink_rate_of, stratified_resamples)
    out_dir = out_dir or f'{results_dir}/{run}'
    os.makedirs(out_dir, exist_ok=True)
    rate = mislink_rate_of(data_dir)

    # everything chosen on validation
    val_df, _ = load_split(data_dir, 'val', rounds_dir)
    yv, wv = val_df.label.to_numpy().astype(int), eval_weights(val_df, rate)
    if not os.path.exists(f'{results_dir}/{LEXICAL}/retriever_v1_val.csv'):
        score_lexical(data_dir, rounds_dir, 'val', results_dir=results_dir)
    val_scores = {'new': pd.read_csv(f'{results_dir}/{run}/val_scored.csv', keep_default_na=False).score,
                  'baseline 2': pd.read_csv(f'{results_dir}/{baseline}/retriever_v1_val.csv', keep_default_na=False).margin,
                  'word similarity': pd.read_csv(f'{results_dir}/{LEXICAL}/retriever_v1_val.csv', keep_default_na=False).margin}
    thresholds = {k: float(choose_threshold(yv, v.to_numpy(float), wv)[0]) for k, v in val_scores.items()}
    with open(f'{results_dir}/{run}/comparison_val.json') as f:
        chosen = json.load(f)['stopping']
    t1, t2 = chosen['t1'], chosen['t2']

    # the test scores
    df, rounds = load_split(data_dir, split, rounds_dir, max_links, seed)
    if not os.path.exists(f'{out_dir}/{split}_rounds.csv'):
        tok = AutoTokenizer.from_pretrained(BASE_MODEL)
        device, _ = device_and_dtype()
        model = ComparisonModel().to(device)
        model.load_state_dict(torch.load(f'{models_dir}/{run}/model.pt', map_location=device))
        answers(model, Links(df, rounds, tok), tok.pad_token_id, seed=seed).to_csv(f'{out_dir}/{split}_rounds.csv', index=False)
    t = round_table(len(df), pd.read_csv(f'{out_dir}/{split}_rounds.csv', keep_default_na=False))
    every, stopped = stop(t, 2.0, 2.0), stop(t, t1, t2)
    base_dir = out_dir if out_dir != f'{results_dir}/{run}' else results_dir
    if not os.path.exists(f'{base_dir}/{baseline}/retriever_v1_{split}.csv'):
        score_baseline(f'{models_dir}/{baseline}', data_dir, rounds_dir, split, max_links, seed=seed, results_dir=base_dir)
    if not os.path.exists(f'{base_dir}/{LEXICAL}/retriever_v1_{split}.csv'):
        score_lexical(data_dir, rounds_dir, split, max_links, seed=seed, results_dir=base_dir)
    b2 = pd.read_csv(f'{base_dir}/{baseline}/retriever_v1_{split}.csv', keep_default_na=False)
    lx = pd.read_csv(f'{base_dir}/{LEXICAL}/retriever_v1_{split}.csv', keep_default_na=False)
    key = ['site', 'label', 'from_link', 'anchor', 'to_link']
    for name, d in (('baseline 2', b2), ('word similarity', lx)):
        if not d[key].astype(str).equals(df[key].reset_index(drop=True).astype(str)):
            raise ValueError(f'{name} was scored on other {split} links or in another order')

    y, w = df.label.to_numpy().astype(int), eval_weights(df, rate)
    real, fix = (df.source == 'mined').to_numpy(), df.orig_to_link.to_numpy()
    setups = {'new (every candidate)': (every['score'] >= thresholds['new'], every['score'], t['best'][np.arange(len(df)), every['round'] - 1]),
              'new (stopping)': (stopped['flagged'], stopped['score'], stopped['suggestion']),
              'baseline 2': (b2.margin.to_numpy() >= thresholds['baseline 2'], b2.margin.to_numpy(float), b2.best_candidate.to_numpy()),
              'word similarity': (lx.margin.to_numpy() >= thresholds['word similarity'], lx.margin.to_numpy(float), lx.best_candidate.to_numpy())}
    out = {'run': run, 'split': split, 'rate': rate, 'links': len(df), 'real_mislinks': int(real.sum()),
           'from_validation': {'thresholds': thresholds, 't1': t1, 't2': t2}, 'setups': {}}
    for k, (flagged, score, pick) in setups.items():
        m, f = binary_metrics(y, score, np.inf, w), binary_metrics(y, flagged.astype(float), 0.5, w)
        caught = flagged & real
        out['setups'][k] = {'pr_auc': m.get('pr_auc'), 'roc_auc': m.get('roc_auc'), 'recall': f.get('recall'),
                            'flag_rate': f.get('flag_rate'), 'precision': f.get('precision'), 'caught': int(caught.sum()),
                            'right_fix': int((caught & (pick == fix)).sum()), 'no_suggestion': int((caught & (pick == '')).sum())}
    out['checked'] = {'stopping_mean': round(float(stopped['checked'].mean()), 2),
                      'every_candidate_mean': round(float(every['checked'].mean()), 2)}
    samples = {k: [] for k in setups}
    for idx in stratified_resamples(df, n, seed):
        ww = label_weights(y[idx], rate)
        for k, (flagged, score, _) in setups.items():
            samples[k].append((binary_metrics(y[idx], score[idx], np.inf, ww).get('pr_auc', np.nan),
                               binary_metrics(y[idx], flagged[idx].astype(float), 0.5, ww).get('flag_rate', np.nan)))
    samples = {k: np.array(v, dtype=float) for k, v in samples.items()}
    low, high = (1 - CI_LEVEL) / 2 * 100, (1 + CI_LEVEL) / 2 * 100
    for k in setups:
        out['setups'][k]['intervals'] = {m: [round(float(np.nanpercentile(samples[k][:, j], low)), 4),
                                             round(float(np.nanpercentile(samples[k][:, j], high)), 4)]
                                         for j, m in enumerate(('pr_auc', 'flag_rate'))}
    out['differences'] = {}
    for a in ('new (every candidate)', 'new (stopping)'):
        for b in ('baseline 2', 'word similarity'):
            out['differences'][f'{a} - {b}'] = {
                m: {'difference': round(float(np.nanmean(d)), 4), 'ci_low': round(float(np.nanpercentile(d, low)), 4),
                    'ci_high': round(float(np.nanpercentile(d, high)), 4)}
                for j, m in enumerate(('pr_auc', 'flag_rate')) for d in [samples[a][:, j] - samples[b][:, j]]}
    with open(f'{out_dir}/comparison_{split}.json', 'w') as f:
        json.dump(out, f, indent=2, default=float)
    print(json.dumps(out, indent=2, default=float))
    return out


def bench(specs=('8', '16', '16:checkpointing', '32:checkpointing'), sample=3000, steps=8, data_dir=DATA_DIR,
          rounds_dir=None, seed=0):
    """Time and peak memory of training steps on real training links (each spec: links per batch, ':checkpointing' to
    recompute layers), the time of an epoch at that speed, and the time to score the validation links. For choosing
    the batch and planning a GPU run (measure, don't guess)"""
    import time
    from transformers import AutoTokenizer
    device, dtype = device_and_dtype()
    tok = AutoTokenizer.from_pretrained(BASE_MODEL)
    df, rounds = load_split(data_dir, 'train', rounds_dir)
    n = rounds.pages.map(len).to_numpy()
    usable_all = int(((df.label.to_numpy() == 0) & (n > 0)).sum() +
                     sum(f in p for f, p, y in zip(df.orig_to_link, rounds.pages, df.label) if y == 1))
    pick = np.random.default_rng(seed).choice(len(df), min(sample, len(df)), replace=False)
    links = Links(df.iloc[pick].reset_index(drop=True), rounds.iloc[pick].reset_index(drop=True), tok)
    usable = np.flatnonzero((links.target >= 0) & (links.n > 0))
    print(f'== bench on {device} ({dtype}); {usable_all} training links train per epoch', flush=True)
    rng = np.random.default_rng(seed)
    for spec in specs:
        size, ck = int(spec.split(':')[0]), spec.endswith('checkpointing')
        model = ComparisonModel(checkpointing=ck).to(device).train()
        opt = torch.optim.AdamW(model.parameters(), lr=1e-6)
        if device.type == 'cuda':
            torch.cuda.reset_peak_memory_stats()
        times, tokens = [], []
        try:
            for k in range(steps + 2):
                batch = to_device(make_batch(links, rng.choice(usable, size, replace=False), tok.pad_token_id, rng),
                                  device)
                if device.type == 'cuda':
                    torch.cuda.synchronize()
                t = time.perf_counter()
                with (torch.autocast('cuda', dtype=dtype) if dtype else contextlib.nullcontext()):
                    scores, reached = model(batch)
                link_loss(scores, reached, batch['target']).backward()
                opt.step()
                opt.zero_grad(set_to_none=True)
                if device.type == 'cuda':
                    torch.cuda.synchronize()
                if k >= 2:
                    times.append(time.perf_counter() - t)
                    tokens.append(int(batch['prefix_mask'].sum() + batch['block_mask'].sum()))
            per_step = float(np.median(times))
            memory = torch.cuda.max_memory_allocated() / 2 ** 30 if device.type == 'cuda' else float('nan')
            print(f'  {size} links{" checkpointing" if ck else ""}: {per_step:.2f} s per batch, '
                  f'{np.mean(tokens) / per_step:.0f} tokens/s, peak memory {memory:.1f} GiB, '
                  f'epoch {usable_all / size * per_step / 3600:.2f} h', flush=True)
        except torch.OutOfMemoryError:
            print(f'  {size} links{" checkpointing" if ck else ""}: out of memory', flush=True)
        del model, opt
        if device.type == 'cuda':
            torch.cuda.empty_cache()
    model = ComparisonModel().to(device)
    val_df, val_rounds = load_split(data_dir, 'val', rounds_dir, max_links=1000, seed=seed)
    val_links = Links(val_df, val_rounds, tok)
    t = time.perf_counter()
    answers(model, val_links, tok.pad_token_id)
    seconds = time.perf_counter() - t
    full = len(pd.read_csv(f'{data_dir}/val.csv', usecols=['label']))
    print(f'  scoring {len(val_links)} validation links: {seconds:.0f} s (all {full}: {seconds * full / len(val_links) / 60:.1f} min)',
          flush=True)


def main():
    import argparse
    parser = argparse.ArgumentParser(description='The candidate-comparison model (url2vec.comparison).')
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('check', help='check that packed rounds with restarting positions match encoding each block alone')
    p = sub.add_parser('train', help='train the comparison model (models/{run}/, results/{run}/)')
    p.add_argument('--run-name', required=True, help='models/{run} and results/{run}: a quick test needs its own name')
    p.add_argument('--data-dir', default=DATA_DIR)
    p.add_argument('--rounds-dir', default=None, help='default: data/candidates/retriever_v1')
    p.add_argument('--base', default=BASE_MODEL)
    p.add_argument('--epochs', type=float, default=2.0)
    p.add_argument('--lr', type=float, default=3e-5)
    p.add_argument('--head-lr-scale', type=float, default=10.0, help='learning rate of the new comparison layer, x lr')
    p.add_argument('--batch-links', type=int, default=16)
    p.add_argument('--grad-accum', type=int, default=2)
    p.add_argument('--checkpointing', action='store_true', help='recompute layers in the backward pass (less memory)')
    p.add_argument('--max-train-links', type=int, default=None)
    p.add_argument('--max-eval-links', type=int, default=None)
    p.add_argument('--bootstrap', type=int, default=1000)
    p.add_argument('--seed', type=int, default=0)
    p.add_argument('--log-every', type=int, default=100)
    p.add_argument('--rerun', action='store_true')
    p = sub.add_parser('bench', help='time training steps and scoring on this machine (choosing the batch)')
    p.add_argument('specs', nargs='*', default=['8', '16', '16:checkpointing', '32:checkpointing'])
    p = sub.add_parser('baseline', help='score the one-pair model on the candidate lists (results/{run}/retriever_v1_val.*)')
    p.add_argument('model_dir', nargs='?', default=f'./models/{BASELINE}')
    p.add_argument('--data-dir', default=DATA_DIR)
    p.add_argument('--max-links', type=int, default=None, help='quick check: real mislinks and fixes + a sample')
    p.add_argument('--bootstrap', type=int, default=1000)
    sub.add_parser('lexical', help='the word-similarity baseline on the candidate lists (results/lexical_fit/)')
    sub.add_parser('test', help='the one look at test, with everything chosen on validation (results/{run}/comparison_test.json)')
    p = sub.add_parser('compare', help='the new model against the second baseline on validation')
    p.add_argument('run')
    p.add_argument('--baseline', default=BASELINE)
    args = parser.parse_args()
    if args.command == 'baseline':
        score_baseline(args.model_dir, args.data_dir, max_links=args.max_links, bootstrap=args.bootstrap)
    elif args.command == 'test':
        score_test()
    elif args.command == 'lexical':
        score_lexical()
    elif args.command == 'compare':
        compare(args.run, args.baseline)
    elif args.command == 'bench':
        bench(args.specs)
    elif args.command == 'check':
        check()
    elif args.command == 'train':
        train(args.run_name, args.data_dir, args.rounds_dir, args.base, args.epochs, args.lr, args.head_lr_scale,
              args.batch_links, args.grad_accum, args.checkpointing, max_train_links=args.max_train_links,
              max_eval_links=args.max_eval_links, seed=args.seed, bootstrap=args.bootstrap, rerun=args.rerun,
              log_every=args.log_every)


if __name__ == '__main__':
    main()
