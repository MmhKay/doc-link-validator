"""
Formatting links as NLI pairs

premise    = what the author wrote around the link, at a chosen level of context
hypothesis = a statement about where the link goes
label      = entailment (PASS) if the target fits the context, otherwise not (MISLINK)

Every link has a `context`: the text of the block (p/li/td/...) that contains it, with the anchor at
context[context_start:context_end].

Context levels (premise):
    anchor     the anchor text only
    window     up to WINDOW_TOKENS (20) tokens before and after the anchor, from the context, with the anchor marked.
               Tokens are counted with the tokenizer of the model being trained (add_token_window), so the window is
               the same size for every model in its own units
    context    the whole context (block) with the anchor marked (at most CONTEXT_WORDS words on each side)
    page       source page title + nearest section heading + context

The start and end of the text around the anchor are marked by whether the context was cut there (by the window, or
by CONTEXT_WORDS at the context/page levels) or is the real start/end of the block:
    tokens     [CTX] ... [/CTX] at the start/end of the block, [CTX_CUT] ... [/CTX_CUT] where text was cut off
    text       '... ' before / ' ...' after the text where it was cut off, nothing at the start/end of the block

Many links have little or no text around them (a list item that is only a link), and then several levels give the
same input. Results are therefore also reported per context_bin (url2vec.archive.pairwise.train), by how many
tokens there are around the anchor in its context (n = WINDOW_TOKENS):
    none       no text around the anchor: anchor, window and context are the same
    short      1 to n tokens, all inside the window: window and context are the same
    medium     n+1 to 2n tokens, all inside the window: window and context are the same
    long       more than n tokens on at least one side: the context goes beyond the window

Target levels (hypothesis):
    path       target path (+ #fragment)
    title      + target page title and section heading of the fragment
    full       + target page description / first paragraph

Markup (how the parts are labelled):
    text       plain sentences, anchor marked with << >>:
                   Page "Pods", section "What's next": Learn about <<Services>>.
                   The link "Services" leads to the page "Service" (/docs/concepts/services-networking/service). ...
    tokens     special tokens added to the tokenizer (url2vec.archive.pairwise.train.add_markup_tokens), same
               information:
                   [SRC] Pods [SEC] What's next [CTX] Learn about [ANC] Services [/ANC]. [/CTX]
                   [ANC] Services [/ANC] [TGT] Service [PATH] /docs/concepts/services-networking/service [DESC] ...
"""
import pandas as pd

CONTEXT_LEVELS = ('anchor', 'window', 'context', 'page')
TARGET_LEVELS = ('path', 'title', 'full')
MARKUPS = ('text', 'tokens')
CONTEXT_BINS = ('none', 'short', 'medium', 'long')
MARK_OPEN, MARK_CLOSE = '<<', '>>'
CUT_MARK = '...'        # text markup: where the text around the anchor was cut off
# special tokens of the 'tokens' markup, with words whose embeddings they start from
# (see url2vec.archive.pairwise.train)
SPECIAL_TOKENS = {
    '[SRC]': 'source page title',        # page the link is on
    '[SEC]': 'section heading',          # heading above the link
    '[CTX]': 'text context start',       # text around the link starts (start of its block) ...
    '[/CTX]': 'text context end',        # ... ends (end of its block)
    '[CTX_CUT]': 'text context cut start',   # text around the link starts, earlier text was cut off (window)
    '[/CTX_CUT]': 'text context cut end',    # text around the link ends, later text was cut off (window)
    '[ANC]': 'link text start',          # anchor text ...
    '[/ANC]': 'link text end',           # ... ends
    '[TGT]': 'target page title',        # page the link leads to
    '[TSEC]': 'target section heading',  # section of the #fragment
    '[PATH]': 'link path url',           # target path
    '[DESC]': 'page description',        # target description / first paragraph
}
# tokens of the window on each side of the anchor
WINDOW_TOKENS = 20
# words kept on each side of the anchor (context/page levels), and of the target summary, so the pair fits in
# max_length tokens
CONTEXT_WORDS = 60
SUMMARY_WORDS = 40


def _s(value) -> str:
    return value if isinstance(value, str) else ''


def anchor_span(context: str, start, end, anchor: str):
    """(start, end) of the anchor in its context: the stored span if it is valid, else the first occurrence of the
    anchor text; None if the anchor is not in the context"""
    try:
        start, end = int(start), int(end)
    except (TypeError, ValueError):
        start = end = -1
    if 0 <= start < end <= len(context):
        return start, end
    start = context.find(anchor) if anchor else -1
    return (start, start + len(anchor)) if start >= 0 else None


def split_context(row):
    """(text before the anchor, anchor, text after the anchor) in the link's context"""
    context, anchor = _s(row.get('context')), _s(row.get('anchor'))
    span = anchor_span(context, row.get('context_start'), row.get('context_end'), anchor)
    if span is None:
        return '', anchor, (' ' + context) if context else ''
    start, end = span
    return context[:start], context[start:end], context[end:]


def _last_words(text, n):
    words = text.split()
    if len(words) <= n:
        return text
    return ' '.join(words[-n:]) + (' ' if text[-1:].isspace() else '')


def _first_words(text, n):
    words = text.split()
    if len(words) <= n:
        return text
    return (' ' if text[:1].isspace() else '') + ' '.join(words[:n])


def _cut_tokens(texts, tokenizer, n, keep_end):
    """Keeps the last (keep_end) or first n tokens of each text, cutting the original string at token boundaries.
    Returns (pieces, token counts)"""
    stripped = [t.rstrip() if keep_end else t.lstrip() for t in texts]
    # verbose=False: no warning for texts longer than the model's max length (they are only counted here)
    offsets = tokenizer(stripped, add_special_tokens=False, return_offsets_mapping=True,
                        verbose=False)['offset_mapping']
    pieces, counts = [], []
    for text, s, offs in zip(texts, stripped, offsets):
        counts.append(len(offs))
        if len(offs) <= n:
            pieces.append(text)
        elif n == 0:
            pieces.append('')
        elif keep_end:          # s is text without its trailing spaces: same offsets
            pieces.append(text[offs[-n][0]:].lstrip())
        else:                   # s is text without its leading spaces
            shift = len(text) - len(s)
            pieces.append(text[:shift + offs[n - 1][1]])
    return pieces, counts


def context_bin(tokens_before: int, tokens_after: int, n=WINDOW_TOKENS) -> str:
    """How much text there is around the anchor, relative to a window of n tokens on each side (CONTEXT_BINS)"""
    if tokens_before + tokens_after == 0:
        return 'none'
    if tokens_before > n or tokens_after > n:
        return 'long'
    return 'short' if tokens_before + tokens_after <= n else 'medium'


def add_token_window(df: pd.DataFrame, tokenizer, n=WINDOW_TOKENS) -> pd.DataFrame:
    """Adds the window level (window_before / window_after: up to n tokens of the context on each side of the anchor,
    counted with the tokenizer of the model), the number of tokens around the anchor in the context
    (tokens_before / tokens_after) and the context_bin of every link"""
    parts = [split_context(r) for r in df.to_dict('records')]
    before, before_tokens = _cut_tokens([b for b, _, _ in parts], tokenizer, n, keep_end=True)
    after, after_tokens = _cut_tokens([a for _, _, a in parts], tokenizer, n, keep_end=False)
    df = df.copy()
    df['window_before'], df['window_after'] = before, after
    df['tokens_before'], df['tokens_after'] = before_tokens, after_tokens
    # whether the window cut off text of the context (marked in the model input, see mark_anchor)
    df['window_cut_before'] = [t > n for t in before_tokens]
    df['window_cut_after'] = [t > n for t in after_tokens]
    df['context_bin'] = [context_bin(b, a, n) for b, a in zip(before_tokens, after_tokens)]
    return df


def mark_anchor(before: str, anchor: str, after: str, markup='text', cut_before=False, cut_after=False) -> str:
    """The text around the link with the link text wrapped in << >> (or [ANC] [/ANC]). The start and end are marked
    by whether text was cut off there: [CTX_CUT] / [/CTX_CUT] (text: ...) or not: [CTX] / [/CTX] (text: nothing)"""
    before, after = _s(before).lstrip(), _s(after).rstrip()
    if markup == 'tokens':
        start = '[CTX_CUT]' if cut_before else '[CTX]'
        end = '[/CTX_CUT]' if cut_after else '[/CTX]'
        return f'{start} {before}[ANC] {anchor} [/ANC]{after} {end}'
    text = f'{before}{MARK_OPEN}{anchor}{MARK_CLOSE}{after}'.strip()
    return (f'{CUT_MARK} ' if cut_before else '') + text + (f' {CUT_MARK}' if cut_after else '')


def _flag(value) -> bool:
    return value is True or str(value) == 'True'


def _around(row, level, markup):
    """Text around the anchor at the window or context level, anchor marked"""
    if level == 'window':
        if 'window_before' not in row:
            raise ValueError("the window level needs window_before/window_after: call add_token_window(df, tokenizer)")
        return mark_anchor(row['window_before'], _s(row['anchor']), row['window_after'], markup,
                           _flag(row.get('window_cut_before')), _flag(row.get('window_cut_after')))
    before, anchor, after = split_context(row)
    return mark_anchor(_last_words(before, CONTEXT_WORDS), anchor, _first_words(after, CONTEXT_WORDS), markup,
                       len(before.split()) > CONTEXT_WORDS, len(after.split()) > CONTEXT_WORDS)


def premise(row, level='context', markup='text') -> str:
    if level not in CONTEXT_LEVELS:
        raise ValueError(f'unknown context level {level!r}, expected one of {CONTEXT_LEVELS}')
    if markup == 'tokens':
        return _premise_tokens(row, level)
    anchor = _s(row['anchor'])
    if level == 'anchor':
        return f'A link with the text "{anchor}".'
    text = _around(row, level, 'text')
    if level in ('window', 'context'):
        return text
    title, heading = _s(row.get('from_title')), _s(row.get('heading'))
    where = f'Page "{title}"' if title else f'Page {row["from_link"]}'
    if heading and heading != title:
        where += f', section "{heading}"'
    return f'{where}: {text}'


def hypothesis(row, level='full', markup='text') -> str:
    if markup == 'tokens':
        return _hypothesis_tokens(row, level)
    anchor = _s(row['anchor'])
    fragment = _s(row.get('to_fragment'))
    target = row['to_link'] + (f'#{fragment}' if fragment else '')
    if level == 'path':
        return f'The link "{anchor}" leads to {target}.'
    title, section = _s(row.get('to_title')), _s(row.get('to_section'))
    text = f'The link "{anchor}" leads to the page "{title}" ({target})' if title else f'The link "{anchor}" leads to {target}'
    if section and fragment:
        text += f', section "{section}"'
    text += '.'
    if level == 'title':
        return text
    if level == 'full':
        summary = ' '.join(_s(row.get('to_summary')).split()[:SUMMARY_WORDS])
        return f'{text} {summary}' if summary else text
    raise ValueError(f'unknown target level {level!r}, expected one of {TARGET_LEVELS}')


def _premise_tokens(row, level):
    anchor = _s(row['anchor'])
    if level == 'anchor':
        return f'[ANC] {anchor} [/ANC]'
    text = _around(row, level, 'tokens')
    if level in ('window', 'context'):
        return text
    title, heading = _s(row.get('from_title')), _s(row.get('heading'))
    where = f'[SRC] {title or row["from_link"]}'
    if heading and heading != title:
        where += f' [SEC] {heading}'
    return f'{where} {text}'


def _hypothesis_tokens(row, level):
    fragment = _s(row.get('to_fragment'))
    path = f'[PATH] {row["to_link"]}' + (f'#{fragment}' if fragment else '')
    text = f'[ANC] {_s(row["anchor"])} [/ANC]'
    if level == 'path':
        return f'{text} {path}'
    title, section = _s(row.get('to_title')), _s(row.get('to_section'))
    if title:
        text += f' [TGT] {title}'
    if section and fragment:
        text += f' [TSEC] {section}'
    text += f' {path}'
    if level == 'title':
        return text
    if level == 'full':
        summary = ' '.join(_s(row.get('to_summary')).split()[:SUMMARY_WORDS])
        return f'{text} [DESC] {summary}' if summary else text
    raise ValueError(f'unknown target level {level!r}, expected one of {TARGET_LEVELS}')


def to_pairs(df, context='context', target='full', markup='text'):
    """Returns (premises, hypotheses) lists for a DataFrame of links (the window level needs add_token_window first)"""
    if markup not in MARKUPS:
        raise ValueError(f'unknown markup {markup!r}, expected one of {MARKUPS}')
    records = df.to_dict('records')
    return [premise(r, context, markup) for r in records], [hypothesis(r, target, markup) for r in records]
