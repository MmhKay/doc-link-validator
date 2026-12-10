"""
Print the real mislinks of val/test as the model reads them, for review by eye

Each real mislink gets an id (V01.. for validation, T01.. for test, sorted by site, kind, page and anchor, so the
ids stay the same while data/processed is unchanged) and is shown with its fix: the premise once (it is the same
for both), then the hypothesis of the wrong target (label 1) and of the right one (label 0: the mined_fix row, or
the scraped link when the fix is still on today's site and preprocess dropped the mined_fix copy).
Both rows are the ones in data/processed, formatted by url2vec.nli at the chosen levels and markup (default: page
context, full target, special tokens).

The header also shows where the kind comes from (the manual review in real_mislink_review.csv, with its row id, or
the rule of preprocess.mistake_kind_rule when the mistake was not matched to a review row), the commit and its
message, and copies of the same mistake on other pages.

    python -m url2vec.archive.pairwise.show_mislinks                        # all 93, to the terminal
    python -m url2vec.archive.pairwise.show_mislinks --split val --site mdn --kind near_name
    python -m url2vec.archive.pairwise.show_mislinks --id T07 V12           # some of them
    python -m url2vec.archive.pairwise.show_mislinks --out mislinks.txt     # to a file
    python -m url2vec.archive.pairwise.show_mislinks --markup text --context window --tokenizer cross-encoder/nli-deberta-v3-xsmall
"""
import argparse
import posixpath
import textwrap

import pandas as pd

from url2vec.archive.pairwise import nli
from url2vec.preprocess import PROCESSED_DIR

REVIEW_CSV = './data/mined/real_mislink_review.csv'


def _base(paths):
    return paths.map(lambda p: posixpath.basename(p.rstrip('/')))


def load(data_dir=PROCESSED_DIR, splits=('val', 'test')) -> pd.DataFrame:
    """Real mislinks of the splits, each with its fix (fix_* columns), id, review row and copies"""
    df = pd.concat([pd.read_csv(f'{data_dir}/{s}.csv', keep_default_na=False) for s in splits], ignore_index=True)
    # the fix is a mined_fix row, or the scraped link when the fix is still on the site (preprocess drops the
    # mined_fix copy then)
    same = ['site', 'from_link', 'anchor', 'to_link', 'to_fragment']
    wrong = df[df.source == 'mined']
    fix = df[df.source.isin(['mined_fix', 'scraped'])].sort_values('source').drop_duplicates(same)
    fix = fix[same + ['to_title', 'to_summary', 'to_section', 'source']]
    fix = fix.rename(columns={'to_link': 'orig_to_link', 'to_fragment': 'orig_to_fragment', 'to_title': 'fix_title',
                              'to_summary': 'fix_summary', 'to_section': 'fix_section', 'source': 'fix_source'})
    m = wrong.merge(fix, on=['site', 'from_link', 'anchor', 'orig_to_link', 'orig_to_fragment'], how='left')
    assert len(m) == len(wrong), 'a mislink matched more than one fix'
    m[['fix_title', 'fix_summary', 'fix_section', 'fix_source']] = \
        m[['fix_title', 'fix_summary', 'fix_section', 'fix_source']].fillna('')

    # review row: paths in data/processed are where the pages are today, the review has the paths of the commit, so
    # match on the last path segments (with the source page first, then without it for pages renamed since)
    review = pd.read_csv(REVIEW_CSV, keep_default_na=False)
    review = review.assign(fb=_base(review.from_link), tb=_base(review.old_to_link), to_fragment=review.old_to_fragment)
    info = ['review_id', 'review_label', 'date', 'message']
    review = review.rename(columns={'id': 'review_id', 'review': 'review_label'})
    review = review[['site', 'commit', 'anchor', 'fb', 'tb', 'to_fragment'] + info]
    m = m.assign(fb=_base(m.from_link), tb=_base(m.to_link))
    for c in info:
        m[c] = ''
    for key in (['site', 'commit', 'anchor', 'fb', 'tb', 'to_fragment'], ['site', 'commit', 'anchor', 'tb', 'to_fragment']):
        todo = m[m.review_id == ''].drop(columns=info).reset_index()
        hit = todo.merge(review.drop_duplicates(key)[key + info], on=key, how='inner').set_index('index')
        m.loc[hit.index, info] = hit[info].astype(str).to_numpy()

    m = m.sort_values(['split', 'site', 'mismatch_type', 'from_link', 'anchor'], ascending=[False, True, True, True, True])
    m['id'] = [f'{s[0].upper()}{i + 1:02d}' for s, g in m.groupby('split', sort=False) for i in range(len(g))]
    copy_key = m.anchor.str.lower().str.strip() + '|' + m.to_link + '#' + m.to_fragment + '|' + \
        m.orig_to_link + '#' + m.orig_to_fragment
    ids = m.groupby(copy_key).id.agg(list)
    m['copies'] = [', '.join(i for i in ids[k] if i != own) for k, own in zip(copy_key, m.id)]
    return m.drop(columns=['fb', 'tb']).reset_index(drop=True)


def _wrap(label, text, width):
    return textwrap.fill(text, width, initial_indent=f'  {label:<9}', subsequent_indent=' ' * 11,
                         break_long_words=False, break_on_hyphens=False)


def show(row, context='page', target='full', markup='tokens', width=110) -> str:
    fix = {**row, 'to_link': row['orig_to_link'], 'to_fragment': row['orig_to_fragment'], 'to_title': row['fix_title'],
           'to_summary': row['fix_summary'], 'to_section': row['fix_section']}
    if row['review_id']:
        kind = f"{row['mismatch_type']} (review row {row['review_id']}" + \
            (f", labelled '{row['review_label']}')" if row['review_label'] != row['mismatch_type'] else ')')
    else:
        kind = f"{row['mismatch_type']} (rule, not in the review sheet)"
    lines = [f"[{row['id']}] {row['site']} {row['split']} | {kind}",
             f"  commit    {row['commit'][:10]} {row['date'][:10]} {row['message']}".rstrip(),
             f"  page      {row['from_link']}"]
    if row['copies']:
        lines.append(f"  copies    same mistake on other pages: {row['copies']}")
    lines += [_wrap('premise', nli.premise(row, context, markup), width),
              _wrap('wrong', nli.hypothesis(row, target, markup), width),
              _wrap('right', nli.hypothesis(fix, target, markup), width)]
    where = {'mined_fix': 'mined_fix row (the fix as committed)', 'scraped': "scraped row (the fix is still on today's site)",
             '': 'none found: the right target is shown from the mislink row only'}
    lines.append(f"  fix row   {where[row['fix_source']]}")
    return '\n'.join(lines)


def main():
    p = argparse.ArgumentParser(description='Print the real val/test mislinks as model inputs, with their fixes')
    p.add_argument('--data-dir', default=PROCESSED_DIR)
    p.add_argument('--split', choices=['val', 'test', 'all'], default='all')
    p.add_argument('--site', nargs='*')
    p.add_argument('--kind', nargs='*', help='mismatch types to show')
    p.add_argument('--id', nargs='*', help='ids to show, ex. V03 T12')
    p.add_argument('--context', choices=nli.CONTEXT_LEVELS, default='page')
    p.add_argument('--target', choices=nli.TARGET_LEVELS, default='full')
    p.add_argument('--markup', choices=nli.MARKUPS, default='tokens')
    p.add_argument('--tokenizer', help='Hugging Face model id whose tokenizer cuts the window (--context window)')
    p.add_argument('--width', type=int, default=110)
    p.add_argument('--out', help='write to this file instead of the terminal')
    args = p.parse_args()

    df = load(args.data_dir)
    if args.split != 'all':
        df = df[df.split == args.split]
    if args.site:
        df = df[df.site.isin(args.site)]
    if args.kind:
        df = df[df.mismatch_type.isin(args.kind)]
    if args.id:
        df = df[df.id.isin([i.upper() for i in args.id])]
    if args.context == 'window':
        if not args.tokenizer:
            p.error('--context window needs --tokenizer')
        from transformers import AutoTokenizer
        df = nli.add_token_window(df, AutoTokenizer.from_pretrained(args.tokenizer))

    counts = df.groupby(['split', 'mismatch_type']).size().unstack(fill_value=0)
    head = [f'{len(df)} real mislinks, context={args.context} target={args.target} markup={args.markup}',
            counts.to_string(), '']
    text = '\n'.join(head + [show(r, args.context, args.target, args.markup, args.width) + '\n'
                             for r in df.to_dict('records')])
    if args.out:
        with open(args.out, 'w') as f:
            f.write(text)
        print(f'{len(df)} mislinks written to {args.out}')
    else:
        print(text)


if __name__ == '__main__':
    main()
