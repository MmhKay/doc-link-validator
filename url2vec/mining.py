"""
Mining real mislinks from commit history

A commit that keeps a link's anchor text and the text around it (its sentence, or MATCH_WORDS words on each side:
context_similarity) but changes where it points is a candidate "relink".
Only some relinks are human mislink fixes; most are maintenance. Every candidate is kept with a verdict:

    mislink_page      old target was a working page at the time, and was not moved/deleted -> real mislink
    mislink_fragment  same page, old #fragment existed but pointed to the wrong section     -> real mislink
    broken_fix        old target page did not exist (broken link fix, out of scope)
    broken_fragment   old #fragment did not exist on the target page at the time (broken anchor fix)
    moved             old target (page or #section) was deleted/moved in the same commit, is a redirect stub,
                      or is an alias of the new one
    new_page          new target did not exist before this commit (link updated to newly written content)
    related           new target is a parent/child of the old one (made more/less specific); read by hand since
                      2 December 2026, the mistakes among them are labelled and become mislinks
    fragment_added    a #fragment was added to a link to the same page (made more specific)
    fragment_removed  a #fragment was removed
    bulk              the same old->new change was made in many files of the commit (restructuring)
    version_bump      old and new target differ only by a version (ex. kubeadm-config.v1beta2 -> v1beta3)
    target_edited     the old or new target page was edited in the same commit (content moved between pages,
                      ex. a feature gate moved from 'feature-gates' to 'feature-gates-removed')
    editorial         the commit message describes a reorganisation (restructure, consolidate, reduce overlinking,
                      remove duplicates, ...) and does not mention fixing a wrong link
    newer_target      the corrected target page (or #section) did not exist yet when the wrong link was written:
                      the author could not have linked it, the link was updated to newer content

Relinks that the checks above leave as mislink_page/mislink_fragment, but that are not mistakes of the author
(review_verdicts; found by reading all of them, see 01_data_preprocessing.ipynb):

    reverted          the change was itself undone within REVERT_DAYS: the "fix" was the mistake
    mispaired         the same anchor text was relinked more than once on the page in the commit, to different
                      targets: which old link became which new one is ambiguous
    templated         the link is in a templated line (GitLab "Introduced in GitLab 16.8 with a flag ..." history
                      or tier badges, written in older docs outside the {{< history >}} / {{< details >}} blocks)
    renamed_fragment  same page and section, only the #fragment id changed (ex. cross-site_scripting_(xss) ->
                      cross-site_scripting_xss)
    preference        (manual) the old target was fine: the change was style, a site convention or policy. Until
                      2 December 2026 it also covered "the old target worked but a better page existed", which is now
                      a mistake (definition in 01_data_preprocessing.ipynb, *What counts as a mislink*)
    content_update    (manual) the target changed because the docs or the product changed, not because it was wrong
    mislink_repeat    (manual) a real mistake that repeats another one fixed in the same commit, on the same page or
                      the same mistake on another page: one author's mistake is counted once, so only the first row of
                      the group stays a mislink (decision of 2 December 2026). Distinct mistakes are never grouped

Manual labels are read from data/mined/real_mislink_review.csv (column review, the review of October 2026), which also
gives the kind of each real mistake (mistake_kind: near_name, namesake, copy_paste, related_topic, wrong_section), and
then from the files of REVIEW_CSV_UPDATES, whose labels override it (the first review is kept as it was). A mistake
label makes any relink a person read a mislink (also a `related` one); a person's label is final.

Only mislink_page/mislink_fragment are used as real mislinks (url2vec.preprocess.MINED_MISLINK_VERDICTS), but
the other verdicts are kept in data/mined/{site}_mined.csv to look for new mislink patterns.

Usage:
    python -m url2vec.mining clone [site ...]          # partial clone of the upstream repositories
    python -m url2vec.mining mine  [site ...] [--since 2022-01-01] [--max-commits N] [--workers 4]
    python -m url2vec.mining refine [site ...]         # re-apply version_bump/target_edited/editorial/newer_target
    python -m url2vec.mining review [site ...]         # re-apply the verdicts of review_verdicts (no git needed)

Progress and errors are written to data/mined/{site}_mining.log.
"""
import argparse
import difflib
import functools
import json
import multiprocessing as mp
import os
import posixpath
import re
import subprocess
import time
from collections import Counter

import pandas as pd
from bs4 import BeautifulSoup

from . import collect
from .negatives import is_related
from .nli import split_context
from .sites import DATA_DIR, SITES, mined_csv, repo_dir

MAX_FILES_PER_COMMIT = 20      # commits changing more source files are refactors/automation
BULK_REPEATS = 3               # same old->new change in this many files = restructuring
VERSION = re.compile(r'v\d+(?:(?:alpha|beta)\d+)?|\d+[._-]\d+(?:[._-]\d+)?')
MIN_CONTEXT_SIMILARITY = 0.6   # the removed and added link must sit in (almost) the same text
MATCH_WORDS = 20               # words on each side of the anchor compared (about a sentence)
SENTENCE_END = re.compile(r'(?<=[.!?])\s+')
# memory: each worker parses whole pages and caches site snapshots, so use a few workers and restart them regularly
DEFAULT_WORKERS = min(4, os.cpu_count() or 1)
COMMITS_PER_CHUNK = 4
CHUNKS_PER_WORKER = 100        # a worker is replaced after 400 commits, releasing its memory
SNAPSHOTS_PER_WORKER = 8       # site snapshots (page index at a commit) cached per worker
FETCH_BATCH = 5000             # blobs per fetch for partial clones (fewer, larger pack files)
EDITORIAL = re.compile(
    r'\b(restructur\w*|consolidat\w*|refactor\w*|reorg\w*|overlink\w*|duplicat\w*|clean(ing|s)?[ -]?up|'
    r'split\w*|deprecat\w*|remov\w* (development|outdated|old|deprecated) \w+|batch \d+)', re.I)
FIX_MESSAGE = re.compile(
    r'\b(wrong|incorrect|correct(ed|s)?|fix(es|ed)?|right|proper|mis-?link(ed)?|point(s|ed)? to)\b.{0,40}'
    r'\b(link|url|href|anchor|ref(erence)?)s?\b|\b(link|url|href)s?\b.{0,40}\b(wrong|incorrect|fix(es|ed)?)\b', re.I)
# raw link targets in markdown/HTML/Hugo source, used to skip file changes that cannot contain a relink
RAW_HREF = re.compile(r'\]\(\s*<?([^)\s>]+)|href\s*=\s*["\']([^"\']+)|\{\{[<%]\s*(?:rel)?ref\s+["\']?([^"\'\s>%]+)')

MINED_COLUMNS = ['site', 'verdict', 'commit', 'date', 'message', 'fix_message', 'file', 'from_link', 'from_title',
                 'heading', 'anchor', 'context', 'context_start', 'context_end',
                 'old_to_link', 'old_to_fragment', 'old_to_title', 'old_to_summary', 'old_to_section',
                 'new_to_link', 'new_to_fragment', 'new_to_title', 'new_to_summary', 'new_to_section',
                 'old_to_linked_on_page', 'mistake_kind', 'kind_guess']


def git(repo, *args, **kwargs) -> str:
    return subprocess.run(['git', '-C', repo, *args], check=True, capture_output=True, text=True, **kwargs).stdout


def clone(site: str):
    """Clones the site repository without a working tree (and without large or, for GitLab, any file contents)"""
    cfg, dest = SITES[site], repo_dir(site)
    if os.path.exists(dest):
        print(f'{dest} exists, fetching new commits')
        subprocess.run(['git', '-C', dest, 'fetch', '--quiet'], check=True)
        return
    cmd = ['git', 'clone', '--quiet', '--no-checkout', '--single-branch', f'--filter={cfg["clone_filter"]}']
    if cfg.get('shallow_since'):
        cmd.append(f'--shallow-since={cfg["shallow_since"]}')
    subprocess.run(cmd + [cfg['repo_url'], dest], check=True)


def list_commits(site, since=None, max_files=MAX_FILES_PER_COMMIT):
    """Non-merge commits that modify source files under the site's content dir: [(commit, parent, date, subject, files)]"""
    cfg, repo = SITES[site], repo_dir(site)
    args = ['log', '--no-merges', '--no-renames', '--raw', '--no-abbrev', '--format=%x1e%H%x1f%P%x1f%aI%x1f%s']
    if since:
        args.append(f'--since={since}')
    out = git(repo, *args, '--', cfg['repo_content_dir'])
    commits, skipped = [], 0
    for record in out.split('\x1e')[1:]:
        header, *lines = record.strip('\n').split('\n')
        sha, parents, date, subject = header.split('\x1f', 3)
        if not parents:
            continue
        files = []
        for line in lines:
            if not line.startswith(':'):
                continue
            meta, path = line.split('\t', 1)
            _, _, old, new, status = meta.split()
            if status == 'M' and path.lower().endswith(collect.SOURCE_EXT):
                files.append((old, new, path))
        if len(files) > max_files:
            skipped += 1
        elif files:
            commits.append((sha, parents.split()[0], date, subject, files))
    return commits, skipped


class Blobs:
    """Reads blobs ('<oid>' or '<commit>:<path>') through one long-running `git cat-file --batch`"""

    def __init__(self, repo):
        self.proc = subprocess.Popen(['git', '-C', repo, 'cat-file', '--batch'], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def read(self, spec: str):
        self.proc.stdin.write(spec.encode() + b'\n')
        self.proc.stdin.flush()
        header = self.proc.stdout.readline().split()
        if len(header) < 3 or header[1] == b'missing':
            return None
        data = self.proc.stdout.read(int(header[2]))
        self.proc.stdout.read(1)
        return data.decode('utf-8', errors='replace')


# ---- per-worker state (set by _init_worker) ----
_W = {}


def mining_log(site: str) -> str:
    return f'{os.path.dirname(mined_csv(site))}/{site}_mining.log'


def log(site, message):
    with open(mining_log(site), 'a') as f:
        f.write(message + '\n')


def _init_worker(site, served_now, aliases_now):
    cfg = SITES[site]
    _W.update(site=site, cfg=cfg, repo=repo_dir(site), blobs=Blobs(repo_dir(site)),
              served_now=served_now, aliases_now=aliases_now, partial=cfg['clone_filter'] == 'blob:none')


@functools.lru_cache(maxsize=SNAPSHOTS_PER_WORKER)
def tree_index(commit: str):
    """Approximate page index of the site at a commit: {path form: served path}, {served path: file in repo}"""
    cfg = _W['cfg']
    content_dir = cfg['repo_content_dir']
    files = git(_W['repo'], 'ls-tree', '-r', '--name-only', commit, '--', content_dir).split('\n')
    index, by_path = {}, {}
    for file in files:
        if not file.lower().endswith(collect.PAGE_EXT):
            continue
        rel = posixpath.relpath(file, content_dir)
        name = posixpath.basename(rel)
        if name.startswith('_') and not name.startswith('_index.'):
            continue
        by_file = collect.canon_path(cfg['route_base'] + '/' + rel)
        # served path (slug/url front matter) is taken from today's site when the file still exists
        served = _W['served_now'].get(rel, by_file)
        index[by_file] = index[served] = served
        by_path.setdefault(served, file)
    for alias, served in _W['aliases_now'].items():
        if served in by_path:
            index.setdefault(alias, served)
    return index, by_path


def page_at(commit, path):
    """(front matter, rendered soup, file) of the page served at path in commit, or None"""
    _, by_path = tree_index(commit)
    file = by_path.get(path)
    text = _W['blobs'].read(f'{commit}:{file}') if file else None
    if text is None:
        return None
    meta, body = collect.parse_source(text)
    return meta, BeautifulSoup(collect.render_source(body, _W['cfg'].get('drop_blocks', ())), 'html.parser'), file


def target_info(commit, path, fragment):
    """(title, summary, section heading of fragment, fragment ids, front matter) of a target page at a commit"""
    page = page_at(commit, path)
    if page is None:
        return '', '', '', set(), {}
    meta, soup, file = page
    record = collect.page_record(path, meta, soup, file, _W['cfg']['heading_style'])
    soup.decompose()
    fragments = dict(json.loads(record['fragments']))
    return record['title'], record['summary'], fragments.get(fragment, ''), set(fragments), meta


def links_in(text, file, commit):
    """Links of one version of a source file, resolved against the site as it was at that commit"""
    cfg = _W['cfg']
    rel = posixpath.relpath(file, cfg['repo_content_dir'])
    meta, body = collect.parse_source(text)
    if not collect.is_page(rel, meta) or collect.is_redirect_stub(meta):
        return None, None, []
    from_link = collect.page_path('/root/' + rel, '/root', meta, cfg['route_base'], cfg['strip_number_prefix'])
    soup = BeautifulSoup(collect.render_source(body, cfg.get('drop_blocks', ())), 'html.parser')
    index, _ = tree_index(commit)
    links, _, _ = collect.extract_links(soup, rel, from_link, cfg['base_url'], index, cfg['route_base'])
    soup.decompose()
    title = meta.get('title') if isinstance(meta.get('title'), str) else ''
    return from_link, collect.canon_text(title), links


def raw_hrefs(text: str) -> Counter:
    return Counter(next(g for g in m.groups() if g) for m in RAW_HREF.finditer(text))


def near_anchor(link) -> str:
    """The anchor with up to MATCH_WORDS words on each side of it, from its context"""
    before, anchor, after = split_context(link)
    return ' '.join(before.split()[-MATCH_WORDS:] + [anchor] + after.split()[:MATCH_WORDS])


def anchor_sentence(link) -> str:
    """The sentence of the context that holds the anchor (split after . ! ? and a space)"""
    before, anchor, after = split_context(link)
    return (SENTENCE_END.split(before)[-1] + anchor + SENTENCE_END.split(after, maxsplit=1)[0]).strip()


def context_similarity(old, new) -> float:
    """How alike the text around two links is: the higher of the similarity of their sentences and of the
    MATCH_WORDS words on each side. Either one passing MIN_CONTEXT_SIMILARITY pairs the links (decision of
    3 November 2026, 01_data_preprocessing.ipynb, Mining Commit History): the window alone missed 2 real mislinks that
    the sentence check of the October mining run found, whose sentence stayed but whose neighbouring text was
    rewritten or which moved to a block of their own"""
    ratio = lambda a, b: difflib.SequenceMatcher(None, a, b).ratio()
    return max(ratio(anchor_sentence(old), anchor_sentence(new)), ratio(near_anchor(old), near_anchor(new)))


def _changed(links, keys, other_keys, kept):
    """The links whose key occurs fewer times in other_keys: as many copies as the count went down by, those not
    kept in place by the alignment first (the others are the same link, unchanged elsewhere on the page)"""
    counts, other = Counter(keys), Counter(other_keys)
    out = []
    for k, n in counts.items():
        if other[k] < n:
            copies = sorted((i for i, key in enumerate(keys) if key == k), key=lambda i: i in kept)
            out += copies[:n - other[k]]
    return [links[i] for i in sorted(out)]


def pair_relinks(old_links, new_links):
    """Pairs links that disappeared with links that appeared with the same anchor in (almost) the same text.

    When a page has several copies of a link (same anchor and target) and only some of them changed, the changed ones
    are found by aligning the old and new links in page order: the copies that stay in place are not removed (before
    3 November 2026 all copies counted as removed and the first one on the page was paired, with its heading and
    context: ex. a GitLab fix under 'Project-level analytics' recorded under 'Group-level analytics')"""
    key = lambda l: (l['anchor'].lower(), l['to_link'], l['to_fragment'])
    old_keys, new_keys = list(map(key, old_links)), list(map(key, new_links))
    blocks = difflib.SequenceMatcher(None, old_keys, new_keys, autojunk=False).get_matching_blocks()
    kept_old = {a + i for a, _, size in blocks for i in range(size)}
    kept_new = {b + i for _, b, size in blocks for i in range(size)}
    removed = _changed(old_links, old_keys, new_keys, kept_old)
    added = _changed(new_links, new_keys, old_keys, kept_new)
    pairs, used = [], set()
    for r in removed:
        best, best_score = None, MIN_CONTEXT_SIMILARITY
        for i, a in enumerate(added):
            if i in used or a['anchor'].lower() != r['anchor'].lower():
                continue
            score = context_similarity(r, a)
            if score >= best_score:
                best, best_score = i, score
        if best is not None:
            used.add(best)
            pairs.append((r, added[best]))
    return pairs


def classify(old, new, commit, parent):
    """Verdict for a relink old -> new (see module docstring) and target info of both sides"""
    o_title, o_summary, o_section, o_frags, o_meta = target_info(parent, old['to_link'], old['to_fragment'])
    n_title, n_summary, n_section, _, n_meta = target_info(commit, new['to_link'], new['to_fragment'])
    info = dict(old_to_title=o_title, old_to_summary=o_summary, old_to_section=o_section,
                new_to_title=n_title, new_to_summary=n_summary, new_to_section=n_section)
    parent_index, _ = tree_index(parent)
    commit_index, _ = tree_index(commit)

    if old['to_link'] == new['to_link']:
        if not old['to_fragment']:
            return 'fragment_added', info
        if not new['to_fragment']:
            return 'fragment_removed', info
        if old['to_fragment'] not in o_frags:
            return 'broken_fragment', info
        # the old section was renamed/removed in this commit
        if old['to_fragment'] not in target_info(commit, old['to_link'], '')[3]:
            return 'moved', info
        return 'mislink_fragment', info
    if not old['target_exists'] or old['to_link'] not in parent_index:
        return 'broken_fix', info
    if old['to_link'] not in commit_index or o_meta.get('redirect_to') or o_meta.get('redirect'):
        return 'moved', info
    if old['to_fragment']:
        if old['to_fragment'] not in o_frags:
            return 'broken_fragment', info
        # the linked section was removed from the old page in this commit (content moved to the new target)
        if old['to_fragment'] not in target_info(commit, old['to_link'], '')[3]:
            return 'moved', info
    new_aliases = n_meta.get('aliases') or n_meta.get('redirect_from') or []
    new_aliases = [new_aliases] if isinstance(new_aliases, str) else new_aliases
    if any(isinstance(a, str) and collect.canon_path(a) == old['to_link'] for a in new_aliases):
        return 'moved', info
    if new['to_link'] not in parent_index:
        return 'new_page', info
    if is_related(old['to_link'], new['to_link']):
        return 'related', info
    return 'mislink_page', info


def prefetch_targets(sha, parent, pairs):
    """For partial clones: download the target pages that classify() will read in one request per commit"""
    wanted = {}
    for _, _, _, old, new in pairs:
        for commit, path in ((parent, old['to_link']), (sha, new['to_link']), (sha, old['to_link'])):
            file = tree_index(commit)[1].get(path)
            if file:
                wanted.setdefault(commit, set()).add(file)
    oids = []
    for commit, files in wanted.items():
        out = git(_W['repo'], 'ls-tree', commit, '--', *sorted(files))
        oids += [line.split()[2] for line in out.splitlines() if line.split()[1] == 'blob']
    fetch_blobs(_W['repo'], oids)


def mine_commit(item):
    sha, parent, date, subject, files = item
    blobs, rows, pairs = _W['blobs'], [], []
    old_targets = {}     # file -> how many links of the old version point to each page
    for old_oid, new_oid, file in files:
        old_text, new_text = blobs.read(old_oid), blobs.read(new_oid)
        if old_text is None or new_text is None or raw_hrefs(old_text) == raw_hrefs(new_text):
            continue
        try:
            from_link, from_title, old_links = links_in(old_text, file, parent)
            _, _, new_links = links_in(new_text, file, sha)
            pairs += [(file, from_link, from_title, old, new) for old, new in pair_relinks(old_links, new_links)]
            old_targets[file] = Counter(l['to_link'] for l in old_links)
        except Exception as e:      # one malformed historical file should not stop the whole mining run
            log(_W['site'], f'{sha[:10]} {file}: {type(e).__name__}: {e}')
    if pairs and _W['partial']:
        try:
            prefetch_targets(sha, parent, pairs)
        except subprocess.CalledProcessError as e:      # fall back to fetching each page when it is read
            log(_W['site'], f'{sha[:10]} prefetch failed: {e}')
    for file, from_link, from_title, old, new in pairs:
        try:
            verdict, info = classify(old, new, sha, parent)
            rows.append({
                'site': _W['site'], 'verdict': verdict, 'commit': sha, 'date': date, 'message': subject,
                'fix_message': bool(FIX_MESSAGE.search(subject)), 'file': file,
                'from_link': from_link, 'from_title': from_title, 'heading': old['heading'],
                'anchor': old['anchor'], 'context': old['context'], 'context_start': old['context_start'],
                'context_end': old['context_end'], 'old_to_link': old['to_link'], 'old_to_fragment': old['to_fragment'],
                'new_to_link': new['to_link'], 'new_to_fragment': new['to_fragment'], **info,
                # the wrong target is also linked elsewhere on the page before the fix (a clue for copy_paste that
                # today's page often no longer has)
                'old_to_linked_on_page': old_targets[file][old['to_link']] > 1,
            })
        except Exception as e:
            log(_W['site'], f'{sha[:10]} {file}: {type(e).__name__}: {e}')
    # the same old->new change in many files of one commit is a restructuring, not a fix of a mistake
    changes = Counter((r['old_to_link'], r['new_to_link']) for r in rows)
    for r in rows:
        if r['verdict'] in MISLINK_VERDICTS and changes[(r['old_to_link'], r['new_to_link'])] >= BULK_REPEATS:
            r['verdict'] = 'bulk'
    return rows


def current_site_paths(site):
    """Served path of every source file (by path relative to the content root) and aliases on the site today"""
    cfg = SITES[site]
    files = collect.all_pages_in_folder(cfg['content_root'], cfg['exclude_dirs'], collect.PAGE_EXT)
    served = {}
    for f in files:
        meta, _ = collect.read_source(f)
        rel = os.path.relpath(f, cfg['content_root']).replace(os.sep, '/')
        served[rel] = collect.page_path(f, cfg['content_root'], meta, cfg['route_base'], cfg['strip_number_prefix'])
    index = collect.build_page_index(files, cfg['content_root'], cfg['route_base'], cfg['strip_number_prefix'])
    aliases = {k: v for k, v in index.items() if k != v}
    return served, aliases


def fetch_blobs(repo, oids, batch=FETCH_BATCH) -> int:
    """For partial clones (no file contents): download the missing blobs among oids, in batches. Returns the count"""
    if not oids:
        return 0
    missing = subprocess.run(['git', '-C', repo, 'cat-file', '--batch-check'], input='\n'.join(oids),
                             capture_output=True, text=True,
                             env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'}).stdout
    missing = [line.split()[0] for line in missing.splitlines() if line.endswith('missing')]
    for i in range(0, len(missing), batch):
        subprocess.run(['git', '-C', repo, '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '--quiet', '--no-tags',
                        '--no-write-fetch-head', '--recurse-submodules=no', '--filter=blob:none', '--stdin',
                        'origin'], input='\n'.join(missing[i:i + batch]), text=True, check=True)
    return len(missing)


def prefetch(site, commits):
    """For partial clones, download the old and new version of every file the selected commits modify"""
    count = fetch_blobs(repo_dir(site), [oid for c in commits for o, n, _ in c[4] for oid in (o, n)])
    print(f'fetched {count} missing blobs')


def file_versions(commit, file):
    """[(commit, blob, path)] of every version of file up to commit, newest first, following renames"""
    # without file contents (GitLab), only exact renames: detecting edited renames downloads blobs one by one
    renames = ['-M100%'] if _W['partial'] else []
    out = git(_W['repo'], 'log', '--follow', *renames, '--format=%x1e%H', '--raw', '--no-abbrev', commit, '--', file)
    versions = []
    for record in out.split('\x1e')[1:]:
        sha, *lines = record.strip('\n').split('\n')
        raw = next((line for line in lines if line.startswith(':')), None)
        if raw:
            meta, paths = raw.split('\t', 1)
            if not meta.split()[4].startswith('D'):
                versions.append((sha, meta.split()[3], paths.split('\t')[-1]))
    return versions


def link_written(row, versions):
    """Commit that wrote the wrong link: oldest of the file versions (newest first, from the parent of the fix)
    in an unbroken run that has the link (or the oldest version: file creation or the start of a shallow clone)"""

    def has_link(i):
        sha, blob, path = versions[i]
        try:
            _, _, links = links_in(_W['blobs'].read(blob), path, sha)
        except Exception:       # unparsable old version: count it as having the link
            return True
        return any(l['anchor'].lower() == row['anchor'].lower() and l['to_link'] == row['old_to_link']
                   and l['to_fragment'] == row['old_to_fragment'] for l in links)

    if not versions or not has_link(0):
        return None
    # pages have hundreds of versions: look 1, 2, 4, ... versions back, then bisect (links rarely come and go)
    present, step = 0, 1
    while present + step < len(versions) and has_link(present + step):
        present, step = present + step, step * 2
    absent = min(present + step, len(versions))
    while absent - present > 1:
        mid = (present + absent) // 2
        present, absent = (mid, absent) if has_link(mid) else (present, mid)
    return versions[present][0]


def existed_at(commit, parent, path, fragment=''):
    """Whether the page served at path in parent (and its #fragment) already existed at commit, under any path"""
    if path not in tree_index(commit)[0]:
        file = tree_index(parent)[1].get(path)
        if not file:
            return False
        # renamed/moved page: its file (under its name at the time) is a version older than commit
        for sha, _, old_file in file_versions(parent, file):
            if is_ancestor(sha, commit):
                return not fragment or fragment in section_ids_of_file(commit, old_file)
        return False
    return not fragment or fragment in target_info(commit, path, '')[3]


def is_ancestor(a, b) -> bool:
    return subprocess.run(['git', '-C', _W['repo'], 'merge-base', '--is-ancestor', a, b]).returncode == 0


def section_ids_of_file(commit, file):
    text = _W['blobs'].read(f'{commit}:{file}') if file else None
    if text is None:
        return set()
    _, body = collect.parse_source(text)
    soup = BeautifulSoup(collect.render_source(body), 'html.parser')
    ids = {f for f, _ in collect.page_fragments(soup, _W['cfg']['heading_style'])}
    soup.decompose()
    return ids


def newer_targets(site, df: pd.DataFrame, served, aliases) -> pd.Series:
    """Mislinks whose corrected target did not exist yet when the wrong link was written"""
    _init_worker(site, served, aliases)
    newer = pd.Series(False, index=df.index)
    todo = {}
    for i in df.index[df.verdict.isin(MISLINK_VERDICTS)]:
        try:
            parent = git(_W['repo'], 'rev-parse', df.at[i, 'commit'] + '^').strip()
            todo[i] = parent, file_versions(parent, df.at[i, 'file'])
        except subprocess.CalledProcessError as e:
            log(site, f'newer_target {df.at[i, "commit"][:10]}: {e}')
    if _W['partial']:
        try:        # one request for all old versions instead of one per link
            fetch_blobs(_W['repo'], [blob for _, versions in todo.values() for _, blob, _ in versions])
        except subprocess.CalledProcessError as e:
            log(site, f'newer_target prefetch failed: {e}')
    for i, (parent, versions) in todo.items():
        row = df.loc[i]
        try:
            written = link_written(row, versions)
            if written:
                newer[i] = not existed_at(written, parent, row['new_to_link'], row['new_to_fragment'])
        except Exception as e:
            log(site, f'newer_target {row["commit"][:10]} {row["file"]}: {type(e).__name__}: {e}')
    return newer


def refine_verdicts(site, df: pd.DataFrame) -> pd.DataFrame:
    """Re-labels mislinks that are version bumps or a side effect of editing the target pages in the same commit"""
    cfg, repo = SITES[site], repo_dir(site)
    served, aliases = current_site_paths(site)
    df = df.copy()
    candidates = df.verdict.isin(MISLINK_VERDICTS)
    for i in df.index[candidates]:
        old, new = df.at[i, 'old_to_link'], df.at[i, 'new_to_link']
        if old != new and VERSION.sub('#', old) == VERSION.sub('#', new):
            df.at[i, 'verdict'] = 'version_bump'
    edited = {}
    for sha in df.loc[df.verdict.isin(MISLINK_VERDICTS), 'commit'].unique():
        files = git(repo, 'show', '--no-renames', '--name-only', '--format=', sha, '--', cfg['repo_content_dir'])
        paths = {}
        for file in files.split():
            rel = posixpath.relpath(file, cfg['repo_content_dir'])
            paths[file] = {served.get(rel, ''), collect.canon_path(cfg['route_base'] + '/' + rel)} - {''}
        edited[sha] = paths
    for i in df.index[df.verdict.isin(MISLINK_VERDICTS)]:
        # pages edited in the commit, other than the one containing the link (ex. feature-gates/<gate>.md)
        others = {p for file, ps in edited[df.at[i, 'commit']].items() if file != df.at[i, 'file'] for p in ps}
        targets = (df.at[i, 'old_to_link'], df.at[i, 'new_to_link'])
        if any(p == t or p.startswith(t + '/') for p in others for t in targets):
            df.at[i, 'verdict'] = 'target_edited'
    for i in df.index[df.verdict.isin(MISLINK_VERDICTS)]:
        message = df.at[i, 'message']
        if EDITORIAL.search(message) and not FIX_MESSAGE.search(message):
            df.at[i, 'verdict'] = 'editorial'
    df.loc[newer_targets(site, df, served, aliases), 'verdict'] = 'newer_target'
    return df


# templated lines of GitLab docs: version history and tier badges written as text (before the shortcode blocks)
TEMPLATED = re.compile(r'^(?:Introduced|Enabled|Generally available|Changed|Removed|Deprecated|Moved|Renamed)\b'
                       r'.{0,80}\bGitLab \d|^(?:Tier|Offering|Status):')
REVERT_DAYS = 90            # a change undone within this many days was itself the mistake
MISLINK_VERDICTS = ('mislink_page', 'mislink_fragment')
REVIEW_CSV = f'{DATA_DIR}/mined/real_mislink_review.csv'
# a later review of the same relinks: its labels override those of REVIEW_CSV (the first review is kept as it was)
REVIEW_CSV_UPDATES = (f'{DATA_DIR}/mined/real_mislink_review_2026-12-02.csv',)
REVIEW_KEY = ['site', 'commit', 'from_link', 'anchor', 'old_to_link', 'old_to_fragment', 'new_to_link', 'new_to_fragment']
NOT_MISTAKES = ('reverted', 'mispaired', 'templated', 'renamed_fragment', 'preference', 'content_update')
MISTAKE_KINDS = ('near_name', 'namesake', 'copy_paste', 'related_topic', 'wrong_section')
# a real mistake that repeats another one fixed in the same commit (on the same page, or the same mistake on another
# page): one author's mistake is counted once, so only the first row of the group stays a mislink
REPEAT = 'mislink_repeat'


def _fragment_key(fragment: str) -> str:
    return re.sub(r'[^a-z0-9]', '', fragment.lower())


def review_verdicts(site, df: pd.DataFrame, review_csv=REVIEW_CSV) -> pd.DataFrame:
    """Re-labels mislink_page/mislink_fragment relinks that are not mistakes (see the module docstring), and adds the
    manual labels of review_csv: non-mistake verdicts, and the mistake_kind of real mistakes. Reads no git data"""
    df = df.copy()
    # a fresh mine leaves the column empty (NaN, float): make it text before the review labels are written in
    df['mistake_kind'] = df['mistake_kind'].fillna('').astype(str) if 'mistake_kind' in df else ''
    mislink = lambda: df.verdict.isin(MISLINK_VERDICTS)
    df.loc[mislink() & df.context.str.contains(TEMPLATED), 'verdict'] = 'templated'
    same_section = (df.old_to_link == df.new_to_link) & (
        (df.old_to_fragment.map(_fragment_key) == df.new_to_fragment.map(_fragment_key))
        | ((df.old_to_section != '') & (df.old_to_section == df.new_to_section)))
    df.loc[mislink() & same_section, 'verdict'] = 'renamed_fragment'
    # the same anchor relinked more than once on a page in one commit, from and to different targets
    for _, g in df.groupby([df.commit, df.from_link, df.anchor.str.lower()]):
        if len(g) > 1 and len(set(zip(g.old_to_link, g.old_to_fragment))) > 1 and \
                len(set(zip(g.new_to_link, g.new_to_fragment))) > 1:
            df.loc[g.index[g.verdict.isin(MISLINK_VERDICTS)], 'verdict'] = 'mispaired'
    # undone within REVERT_DAYS (by any later relink of the same anchor on the page, whatever its verdict)
    dates = pd.to_datetime(df.date, utc=True)
    changes = {}
    for i, k in enumerate(zip(df.from_link, df.anchor.str.lower(), df.old_to_link, df.old_to_fragment, df.new_to_link,
                              df.new_to_fragment)):
        changes.setdefault(k, []).append(dates.iloc[i])
    for i in df.index[mislink()]:
        back = (df.at[i, 'from_link'], df.at[i, 'anchor'].lower(), df.at[i, 'new_to_link'], df.at[i, 'new_to_fragment'],
                df.at[i, 'old_to_link'], df.at[i, 'old_to_fragment'])
        t = dates[i]
        if any(t < d <= t + pd.Timedelta(days=REVERT_DAYS) for d in changes.get(back, [])):
            df.at[i, 'verdict'] = 'reverted'
    if review_csv:
        manual = manual_labels(site, df, (review_csv, *REVIEW_CSV_UPDATES))
        # relinks a person read: mislink candidates, ones already labelled, and parent/child relinks (`related`, read
        # since 2 December 2026)
        candidates = df.verdict.isin(MISLINK_VERDICTS + NOT_MISTAKES + ('related', REPEAT))
        # a mistake label makes the relink a mislink, whatever the checks said; the label of a person is final
        back = candidates & manual.isin(MISTAKE_KINDS) & ~df.verdict.isin(MISLINK_VERDICTS)
        df.loc[back, 'verdict'] = (df.old_to_link == df.new_to_link)[back].map(
            {True: 'mislink_fragment', False: 'mislink_page'})
        df.loc[candidates & manual.isin(NOT_MISTAKES + (REPEAT,)), 'verdict'] = manual
        df.loc[manual.isin(MISTAKE_KINDS), 'mistake_kind'] = manual
    df['kind_guess'] = guess_kinds(df)
    return df


def manual_labels(site, df: pd.DataFrame, review_csvs) -> pd.Series:
    """The review label of every row of df ('' if none), read from review_csvs in order: a later file overrides an
    earlier one. A row is matched on REVIEW_KEY, with the anchor ignoring case: the fixed pairing of repeated links
    (pair_relinks) can record another copy of a reviewed link, with the same text in another case (GitLab 'Pipeline
    variables'). When the miner recorded the same key more than once (the same link fixed twice on a page), a file can
    label one of them with the column `copy` (1 for the first in the mined file, 2 for the next; empty: all of them)"""
    lower = lambda d: d[REVIEW_KEY].assign(anchor=d.anchor.str.lower())
    rows = lower(df).reset_index(drop=True)
    rows['copy'] = rows.groupby(REVIEW_KEY).cumcount() + 1
    out = pd.Series('', index=df.index)
    for path in review_csvs:
        if not os.path.exists(path):
            continue
        review = pd.read_csv(path, keep_default_na=False)
        review = review[review.site == site]
        if review.empty:
            continue
        review = lower(review).assign(review=review.review.to_numpy(),
                                      copy=review['copy'].astype(str).to_numpy() if 'copy' in review else '')
        every = review[review['copy'] == ''].drop_duplicates(REVIEW_KEY)
        labels = rows.merge(every[REVIEW_KEY + ['review']], on=REVIEW_KEY, how='left').review.fillna('')
        one = review[review['copy'] != ''].assign(copy=lambda d: d['copy'].astype(int))
        one = one.drop_duplicates(REVIEW_KEY + ['copy'])
        labels_one = rows.merge(one[REVIEW_KEY + ['copy', 'review']], on=REVIEW_KEY + ['copy'], how='left').review.fillna('')
        labels = labels.where(labels_one == '', labels_one).to_numpy()
        out = out.where(labels == '', labels)
    return out


def guess_kinds(df: pd.DataFrame) -> list:
    """A guess of the mistake_kind of every mislink row (preprocess.mistake_kind_rule, with the targets' titles at the
    commit and whether the wrong target was linked elsewhere on the page then), to make reviewing new ones quicker. It
    is only a guess: the reviewed mistake_kind is what the datasets use"""
    from .preprocess import mistake_kind_rule
    linked = df.old_to_linked_on_page.astype(str) == 'True' if 'old_to_linked_on_page' in df else \
        pd.Series(False, index=df.index)
    return [mistake_kind_rule(o, n, ot, nt, l) if v in MISLINK_VERDICTS else ''
            for v, o, n, ot, nt, l in zip(df.verdict, df.old_to_link, df.new_to_link, df.old_to_title, df.new_to_title,
                                          linked)]


def mine_site(site, since=None, max_commits=None, workers=None):
    commits, skipped = list_commits(site, since)
    if max_commits:
        commits = commits[:max_commits]
    os.makedirs(os.path.dirname(mined_csv(site)), exist_ok=True)
    open(mining_log(site), 'w').close()
    message = f'{len(commits)} commits to scan ({skipped} skipped for changing more than {MAX_FILES_PER_COMMIT} files)'
    print(message)
    log(site, message)
    if SITES[site]['clone_filter'] == 'blob:none':
        prefetch(site, commits)
    served, aliases = current_site_paths(site)
    rows, start = [], time.time()
    with mp.Pool(workers or DEFAULT_WORKERS, initializer=_init_worker, initargs=(site, served, aliases),
                 maxtasksperchild=CHUNKS_PER_WORKER) as pool:
        for i, result in enumerate(pool.imap_unordered(mine_commit, commits, chunksize=COMMITS_PER_CHUNK)):
            rows.extend(result)
            if (i + 1) % 500 == 0 or i + 1 == len(commits):
                log(site, f'{i + 1}/{len(commits)} commits, {len(rows)} relinks, {(time.time() - start) / 60:.0f} min')
    df = pd.DataFrame(rows, columns=MINED_COLUMNS).sort_values(['date', 'commit']).reset_index(drop=True)
    df = review_verdicts(site, refine_verdicts(site, df))
    df.to_csv(mined_csv(site), index=False)
    print(df.verdict.value_counts().to_string())
    return df


def main():
    parser = argparse.ArgumentParser(description='Mine real mislink fixes from the commit history of the sites.')
    parser.add_argument('command', choices=['clone', 'mine', 'refine', 'review'])
    # no `choices`: argparse rejects an empty positional list when it has choices (python < 3.12)
    parser.add_argument('sites', nargs='*', help=f'any of {", ".join(SITES)} (default: all)')
    parser.add_argument('--since', default=None, help='only scan commits after this date (ex. 2022-01-01)')
    parser.add_argument('--max-commits', type=int, default=None, help='scan only the N most recent commits')
    parser.add_argument('--workers', type=int, default=DEFAULT_WORKERS, help='more is faster but uses more memory')
    args = parser.parse_args()
    unknown = set(args.sites) - set(SITES)
    if unknown:
        parser.error(f'unknown site(s) {sorted(unknown)}, expected any of {list(SITES)}')
    for site in args.sites or SITES:
        print(f'== {site}')
        if args.command == 'clone':
            clone(site)
        elif args.command in ('refine', 'review'):
            df = pd.read_csv(mined_csv(site), keep_default_na=False)
            df = review_verdicts(site, refine_verdicts(site, df) if args.command == 'refine' else df)
            df.to_csv(mined_csv(site), index=False)
            print(df.verdict.value_counts().to_string())
        else:
            mine_site(site, args.since, args.max_commits, args.workers)


if __name__ == '__main__':
    main()
