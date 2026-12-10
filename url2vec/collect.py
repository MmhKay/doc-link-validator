"""
Collecting Data

Links should be scraped if they are:
- human generated
- leads to a different page/section within the website
- in the authored part of the page (not in <nav>, etc.)

Paths, URL, text, etc is canonized to ensure training data is consistent.
For example, `https://domain.io/Docs/Concepts/`, `/docs/concepts/_index.md` and `../concepts/` all become `/docs/concepts`.
Paths are in lowercase with no extensions, index files, queries, or trailing slashes.
Texts are unicode-normalized and whitespace collapsed.

Chose to
1. scrape data from unbuilt website source
2. specialize for certain documentation generator tools (Hugo, Jekyll)
because
1. can filter machine-generated data more easily, model will likely be run on raw website source files, and no reason
   to prefer deployed URL over relpath (expect similar pretraining exposure for both)
2. the majority of the chosen websites (MDN, Kubernetes, Github Docs) were built using tools such as Hugo and Jekyll,
   data was scraped from markdown files.

Usage:
    python -m url2vec.collect [site ...]       # default: every site in url2vec.sites.SITES
"""
import argparse
import html
import json
import os
import posixpath
import re
import tomllib
import unicodedata
from urllib.parse import urljoin, urlsplit, unquote

import pandas as pd
import yaml
from bs4 import BeautifulSoup
from markdown_it import MarkdownIt

from .sites import SITES, links_csv, pages_csv, scrape_params

SOURCE_EXT = ('.md', '.mdx', '.markdown')
PAGE_EXT = SOURCE_EXT + ('.html', '.htm')
INDEX_NAMES = {'index', '_index', 'readme'}

# context: text of the block (p/li/td/...) containing the link; context[context_start:context_end] is the anchor.
# to_redirect_stub: the target is a redirect stub (the link works, but only through a redirect; dropped in
# preprocessing)
LINK_COLUMNS = ['from_link', 'to_link', 'to_fragment', 'anchor', 'context', 'context_start', 'context_end',
                'target_exists', 'to_redirect_stub', 'heading']
# generated: the page says in its front matter that it is generated (url2vec.sites generated_front_matter)
PAGE_COLUMNS = ['path', 'title', 'description', 'summary', 'fragments', 'source_file', 'generated']


# Canonize page path forms
def canon_path(path: str) -> str:
    path = unquote(path).replace('\\', '/').lower()
    path = posixpath.normpath('/' + path.lstrip('/'))      # handle '//' or '..'
    head, tail = posixpath.split(path)
    stem, ext = posixpath.splitext(tail)
    if ext in PAGE_EXT:
        tail = stem
    if tail in INDEX_NAMES:
        tail = ''
    return posixpath.join(head, tail).rstrip('/') or '/'


# Canonize scraped text
def canon_text(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFKC', text).split())


# File or image extensions to skip
SKIP_EXT = {'.pdf', '.zip', '.png', '.jpg', '.jpeg', '.gif', '.svg', '.css', '.js', '.xml', '.json'}


# Checks if URL should be scraped
def is_scrape_url(url: str, domain: str) -> bool:
    try:
        parsed = urlsplit(url)
        host = parsed.hostname      # lower-cased, port is stripped
    except ValueError:
        return False
    if parsed.scheme not in ('http', 'https') or host is None:
        return False
    if host.removeprefix('www.') != domain:
        return False
    return posixpath.splitext(parsed.path)[1].lower() not in SKIP_EXT


PARENT_TAGS = ['p', 'li', 'td', 'th', 'dd', 'dt', 'blockquote', 'figcaption']
HEADING_TAGS = ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']
# mark the start and end of the hyperlink inside its block (neither is whitespace, so they survive canon_text)
START, END = '\x00', '\x01'


# Removes START/END marks from text, returning (text, start, end) where text[start:end] is the hyperlink text
def strip_marks(text: str):
    # keep a single space outside of the marks so that removing them does not leave double spaces
    text = re.sub(r'\s*\x00\s*', lambda m: '\x00' if m.group(0) == START else ' \x00', text)
    text = re.sub(r'\s*\x01\s*', lambda m: '\x01' if m.group(0) == END else '\x01 ', text)
    text = canon_text(text)
    out, start, end = [], -1, -1
    for ch in text:
        if ch == START:
            start = len(out)
        elif ch == END:
            end = len(out)
        else:
            out.append(ch)
    if start >= 0 and end < start:
        end = len(out)
    return ''.join(out), start, end


# Returns the parent block (paragraph, list item, table cell, ...) that contains the hyperlink as (text, start, end),
# where text[start:end] is the hyperlink text
def get_link_context(link):
    link_parent = link.find_parent(PARENT_TAGS)      # nearest parent block with PARENT_TAGS
    block = link_parent or link.parent
    parts = []
    started = ended = False

    for s in block.strings:
        # ignore text in nested blocks (ex. sub-lists)
        if s.find_parent(PARENT_TAGS) is not link_parent:
            continue
        in_link = link in s.parents
        # mark starting and ending position of link
        if in_link and not started:
            parts.append(START)
            started = True
        elif started and not ended and not in_link:
            parts.append(END)
            ended = True
        parts.append(s)
    if started and not ended:
        parts.append(END)
    return strip_marks(canon_text(''.join(parts)))


HEADING_ID = re.compile(r'\s*\{\s*#([\w.:-]+)[^}]*\}\s*$')
# GitLab tier badges in headings before 2024 ('## Resolve **(ULTIMATE SAAS BETA)**'), not part of the #fragment id
TIER_BADGE = re.compile(r'\s*\((?:FREE|PREMIUM|ULTIMATE|EXPERIMENT|BETA)\b[A-Z ]*\)\s*$')


# Returns the text of the closest heading above the hyperlink ('' if the link is before any heading)
def get_link_heading(link) -> str:
    heading = link.find_previous(HEADING_TAGS)
    return HEADING_ID.sub('', canon_text(heading.get_text(' '))) if heading else ''


FRONT_MATTER = re.compile(r'\A﻿?(---|\+\+\+)[ \t]*\n(.*?)\n\1[ \t]*(?:\n|\Z)', re.S)
HUGO_REF = re.compile(r'\{\{[<%]\s*(?:rel)?ref\s+(?:path=)?["\']?([^"\'\s>%]+)["\']?.*?[>%]\}\}')
JEKYLL_LINK = re.compile(r'\{%-?\s*(?:link|post_url)\s+(\S+?)\s*-?%\}')
TEMPLATE_TAG = re.compile(r'\{\{[<%].*?[>%]\}\}|\{%.*?%\}|\{\{\s*site\.\w+\s*\}\}', re.S)
TAG_TEXT = re.compile(r'\btext="([^"]*)"')
ADMONITION = re.compile(r'^[ \t]*(?::::|!!!|\?\?\?).*$', re.M)
DATE_PREFIX = re.compile(r'^(\d{4})-(\d{2})-(\d{2})-(.+)$')
NUM_PREFIX = re.compile(r'^\d+[-_.]\s*')
PATH_TOKEN = re.compile(r':(\w+)')
DATE = re.compile(r'(\d{4})-(\d{2})-(\d{2})')

# MDN (KumaScript) macros, ex. {{domxref("Window.fetch", "fetch()")}} or {{Compat}}
KUMA_MACRO = re.compile(r'\{\{\s*([A-Za-z][\w-]*)\s*(?:\((.*?)\))?\s*\}\}', re.S)
KUMA_ARG = re.compile(r'"((?:[^"\\]|\\.)*)"|\'((?:[^\'\\]|\\.)*)\'|(-?\d+)')
# cross-reference macros render as an inline reference to another page: keep their display text
KUMA_XREF = {'domxref', 'cssxref', 'jsxref', 'glossary', 'httpheader', 'httpstatus', 'httpmethod', 'webextapiref',
             'svgattr', 'csp', 'rfc', 'htmlelement', 'svgelement', 'mathmlelement'}
KUMA_ELEMENT = {'htmlelement', 'svgelement', 'mathmlelement'}


# Replaces an MDN macro with the text it displays (cross-references) or nothing (sidebars, badges, live samples)
def render_kuma_macro(match) -> str:
    name = match.group(1).lower()
    if name not in KUMA_XREF:
        return ''
    args = [next(g for g in m.groups() if g is not None) for m in KUMA_ARG.finditer(match.group(2) or '')]
    if not args:
        return ''
    if name == 'rfc':
        return f'RFC {args[0]}'
    text = args[1] if len(args) > 1 and args[1] else args[0]
    # arguments are often already escaped in the source ({{cssxref("&lt;color&gt;")}}): unescape them first, so that
    # readers' '<color>' is not scraped as '&lt;color&gt;'
    text = html.unescape(text)
    text = f'<{text}>' if name in KUMA_ELEMENT and len(args) == 1 else text
    # escaped so that ex. '<script>' stays text instead of becoming an HTML element
    return html.escape(text, quote=False)


# indented code is disabled so that indented admonition bodies are still parsed as text
md_parser = MarkdownIt('commonmark', {'html': True}).enable('table').disable('code')


# Splits text of a source file into front matter (dict) and markdown body
def parse_source(text: str):
    match = FRONT_MATTER.match(text)
    if match is None:
        return {}, text
    try:
        if match.group(1) == '+++':
            meta = tomllib.loads(match.group(2))
        else:
            meta = yaml.safe_load(match.group(2))
    except (yaml.YAMLError, tomllib.TOMLDecodeError, ValueError):     # ValueError: invalid dates (ex. 2022-02-30)
        meta = None
    return (meta if isinstance(meta, dict) else {}), text[match.end():]


# Splits a source file into front matter (dict) and markdown body
def read_source(file_dir):
    try:
        with open(file_dir, 'r', encoding='utf-8') as file:
            text = file.read()
    except (FileNotFoundError, UnicodeDecodeError) as e:
        print(e)
        return {}, ''
    return parse_source(text)


# Checks if a source file is published as a page of its own
def is_page(file_dir, meta) -> bool:
    name = os.path.basename(file_dir)
    #  skip partials (ex. _snippet.mdx)
    if name.startswith('_') and not name.startswith('_index.'):
        return False
    if meta.get('draft') is True or meta.get('headless') is True or meta.get('published') is False:
        return False
    build = meta.get('build') or meta.get('_build')
    return not (isinstance(build, dict) and build.get('render') in (False, 'never'))


# Returns the canonical path the source file is served at
def page_path(file_dir, content_root, meta, route_base='', strip_number_prefix=False) -> str:
    rel = os.path.relpath(file_dir, content_root).replace(os.sep, '/')
    segments = [s for s in canon_path(rel).split('/') if s]
    # handles blog posts in Jekyll
    is_post = '_posts' in segments[:-1]
    if is_post:
        segments = segments[:segments.index('_posts')] + segments[-1:]
    if strip_number_prefix:
        segments = [s if DATE_PREFIX.match(s) else NUM_PREFIX.sub('', s) for s in segments]

    # date of a post comes from the file name, else the front matter
    name = segments[-1] if segments else ''
    dated = DATE_PREFIX.match(name)
    if dated:
        *date, name = dated.groups()
    else:
        date = DATE.match(str(meta.get('date')))
        date = date.groups() if date else None
    slug = meta.get('slug')
    slug = slug.strip() if isinstance(slug, str) and slug.strip() else None

    # front matter can set the whole path (Hugo 'url', Jekyll 'permalink'), possibly as a pattern
    for key in ('url', 'permalink'):
        value = meta.get(key)
        if not (isinstance(value, str) and value.startswith('/')):
            continue
        tokens = {'section': segments[0] if segments else '', 'slug': slug or name, 'title': slug or name, 'filename': name}
        if date:
            tokens.update(zip(('year', 'month', 'day'), date))
        value = PATH_TOKEN.sub(lambda m: tokens.get(m.group(1), m.group(0)), value)
        if ':' not in value:
            return canon_path(value)

    if segments and date and (dated or is_post):
        segments[-1:] = [*date, name]
    # replace last segment with front matter 'slug'
    if slug and '/' in slug:
        segments = [slug]
    elif slug and segments:
        segments[-1] = slug
    return canon_path('/'.join([route_base, *segments]))


# A redirect stub: a placeholder left where a page used to be, that only sends readers to its new location (GitLab:
# front matter redirect_to + 'This document was moved to another location.'). Not a page of its own.
def is_redirect_stub(meta) -> bool:
    return isinstance(meta.get('redirect_to'), str) and bool(meta['redirect_to'].strip())


# Maps every representation of the path (served path, source file path, aliases) to is canonical counterpart
def build_page_index(source_files, content_root, route_base='', strip_number_prefix=False):
    served, by_file, aliases = {}, {}, {}

    for file_dir in source_files:
        meta, _ = read_source(file_dir)
        if not is_page(file_dir, meta):
            continue
        path = page_path(file_dir, content_root, meta, route_base, strip_number_prefix)
        rel = os.path.relpath(file_dir, content_root).replace(os.sep, '/')
        served[path] = path
        by_file[canon_path(route_base + '/' + rel)] = path
        for key in ('aliases', 'redirect_from'):
            value = meta.get(key) or []
            for alias in [value] if isinstance(value, str) else value:
                if isinstance(alias, str):
                    aliases[canon_path(alias)] = path
    # priority is served path > file path > aliases
    return {**aliases, **by_file, **served}


# Maps earlier paths of pages to the path they are served at today, from front matter aliases (all sites), redirect
# stubs (GitLab redirect_to) and a _redirects.txt file in content_root (MDN: one 'old<TAB>new' path per line).
# Paths taken from the commit history (url2vec.mining) use it to find the page as it is today (url2vec.preprocess)
def current_paths(content_root, route_base='', exclude_dirs=(), strip_number_prefix=False, **_) -> dict:
    files = all_pages_in_folder(content_root, exclude_dirs, PAGE_EXT)
    index = build_page_index(files, content_root, route_base, strip_number_prefix)
    moved = {k: v for k, v in index.items() if k != v}
    for file_dir in files:
        meta, _ = read_source(file_dir)
        if is_page(file_dir, meta) and is_redirect_stub(meta):
            target = urlsplit(meta['redirect_to'].strip())
            if target.scheme or target.netloc:
                continue
            rel = os.path.relpath(file_dir, content_root).replace(os.sep, '/')
            stub = page_path(file_dir, content_root, meta, route_base, strip_number_prefix)
            new = canon_path(posixpath.join(route_base, posixpath.dirname(rel), target.path))
            moved[stub] = index.get(new, new)
    redirects = os.path.join(content_root, '_redirects.txt')
    if os.path.exists(redirects):
        with open(redirects, encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split('\t')
                if len(parts) == 2 and not line.startswith('#') and not parts[1].startswith('http'):
                    moved[canon_path(parts[0])] = canon_path(parts[1])
    resolved = {}
    for path in moved:
        seen, p = {path}, moved[path]
        while p in moved and p not in seen:      # follow chains of moves, stop at loops
            seen.add(p)
            p = moved[p]
        resolved[path] = p
    return resolved


# Served paths of the redirect stubs among source_files
def redirect_stub_paths(source_files, content_root, route_base='', strip_number_prefix=False) -> set:
    stubs = set()
    for file_dir in source_files:
        meta, _ = read_source(file_dir)
        if is_page(file_dir, meta) and is_redirect_stub(meta):
            stubs.add(page_path(file_dir, content_root, meta, route_base, strip_number_prefix))
    return stubs


# GitHub-style callouts start a blockquote with a marker ('> [!NOTE]', '> [!warning]', ...; MDN, GitLab, Docker).
# The marker is removed, the note's text and links are kept: they are written by people like the rest of the page
CALLOUT = re.compile(r'^([ \t]*(?:>[ \t]*)+)\[![A-Za-z]+\][ \t]*', re.M)


# Removes shortcode blocks with their content, ex. drop_shortcode_blocks(body, ['details']) removes
# {{< details >}} ... {{< /details >}} (see drop_blocks in url2vec.sites)
def drop_shortcode_blocks(body: str, names=()) -> str:
    for name in names:
        name = re.escape(name)
        body = re.sub(r'\{\{[<%]\s*' + name + r'\b.*?[>%]\}\}.*?\{\{[<%]\s*/\s*' + name + r'\s*[>%]\}\}', '', body,
                      flags=re.S)
    return body


# Converts a markdown body to HTML after removing template syntax of the site generator (and drop_blocks)
def render_source(body: str, drop_blocks=()) -> str:
    body = drop_shortcode_blocks(body, drop_blocks)
    body = CALLOUT.sub(r'\1', body)
    body = HUGO_REF.sub(r'\1', body)
    body = JEKYLL_LINK.sub(r'/\1', body)
    # keep the display text of a tag if it exists (ex. glossary tooltips)
    body = TEMPLATE_TAG.sub(lambda m: (TAG_TEXT.search(m.group(0)) or [None, ''])[1], body)
    body = KUMA_MACRO.sub(render_kuma_macro, body)
    body = ADMONITION.sub('', body)
    return md_parser.render(body)


# Resolves a raw link to (canonical path of landing page, fragment, whether landing page exists)
def resolve_link(href, file_rel, from_link, base_url, page_index, route_base=''):
    domain = urlsplit(base_url).hostname.removeprefix('www.')
    try:
        parts = urlsplit(href)
        full_href = urljoin(urljoin(base_url, from_link + '/'), href)
    except ValueError:
        return None
    if not parts.path or not is_scrape_url(full_href, domain):
        return None

    if parts.scheme or parts.netloc or parts.path.startswith('/'):
        candidates = [canon_path(urlsplit(full_href).path)]
    else:
        # relative links are resolved from the source file in some generators and from the page URL in others
        from_file = canon_path(posixpath.join(route_base, posixpath.dirname(file_rel), parts.path))
        from_url = canon_path(urlsplit(full_href).path)
        candidates = [from_file, from_url] if parts.path.lower().endswith(SOURCE_EXT) else [from_url, from_file]

    path = next((c for c in candidates if c in page_index), candidates[0])
    return page_index.get(path, path), parts.fragment.lower(), path in page_index


# Turns heading text into the #fragment id the site generator gives it
def heading_id(text: str, style='github') -> str:
    text = canon_text(text).lower()
    if style == 'mdn':
        return re.sub(r'[\s]+', '_', re.sub(r'["#$%&+,/:;=?@\[\]^`{|}~\'<>*!]', '', text))
    # goldmark/GitHub style (Hugo, Jekyll, Docusaurus)
    return re.sub(r'\s', '-', re.sub(r'[^\w\- ]', '', text))


# Returns [(fragment id, heading text), ...] for every section of a rendered page that can be linked to
def page_fragments(soup, style='github'):
    fragments = {}
    for heading in soup.find_all(HEADING_TAGS):
        text = canon_text(heading.get_text(' '))
        custom = HEADING_ID.search(text)
        text = TIER_BADGE.sub('', HEADING_ID.sub('', text))
        frag = custom.group(1).lower() if custom else heading_id(text, style)
        if frag:
            fragments.setdefault(frag, text)
    # MDN definition list terms ("- `term`\n  - : definition") are linkable too
    if style == 'mdn':
        for li in soup.find_all('li'):
            sub = li.find('ul', recursive=False)
            if sub and sub.get_text().lstrip().startswith(':'):
                text = canon_text(' '.join(c.get_text(' ') if hasattr(c, 'get_text') else str(c)
                                           for c in li.contents if getattr(c, 'name', None) not in ('ul', 'ol')))
                if text:
                    fragments.setdefault(heading_id(text, style), text)
    # explicit anchors (<a id="x">, <a name="x">, <span id="x">)
    for tag in soup.find_all(attrs={'id': True}):
        fragments.setdefault(tag['id'].lower(), canon_text(tag.get_text(' ')))
    for tag in soup.find_all('a', attrs={'name': True}):
        fragments.setdefault(tag['name'].lower(), '')
    return list(fragments.items())


SUMMARY_WORDS = 60


# Returns the page description: front matter description/summary, else the first paragraph of the page
def page_description(meta):
    for key in ('description', 'summary'):
        value = meta.get(key)
        if isinstance(value, str) and value.strip():
            return canon_text(html.unescape(TEMPLATE_TAG.sub('', KUMA_MACRO.sub(render_kuma_macro, value))))
    return ''


def first_paragraph(soup) -> str:
    for p in soup.find_all('p'):
        # notes, warnings and quotes (blockquotes) are not what the page is about
        if p.find_parent('blockquote'):
            continue
        text = canon_text(p.get_text(' '))
        if len(text.split()) >= 5:
            return ' '.join(text.split()[:SUMMARY_WORDS])
    return ''


# Description of a page that has no description and whose whole text is shorter than STUB_WORDS (the 40 words of a
# description the model reads, url2vec.nli.SUMMARY_WORDS): too short to write a description for
STUB_SUMMARY = 'This page is a stub.'
STUB_WORDS = 40


# Builds the metadata record of a page (used as the hypothesis about what the target page is)
def page_record(path, meta, soup, file_rel='', heading_style='github', generated_front_matter=None) -> dict:
    title = meta.get('title')
    title = canon_text(html.unescape(KUMA_MACRO.sub(render_kuma_macro, title)).replace('`', '')) if isinstance(title, str) else ''
    if not title:
        h1 = soup.find('h1') or soup.find('title')
        title = canon_text(h1.get_text(' ')) if h1 else ''
    description = page_description(meta)
    return {
        'path': path,
        'title': title,
        'description': description,
        'summary': description or first_paragraph(soup) or (
            STUB_SUMMARY if len(soup.get_text(' ').split()) < STUB_WORDS else ''),
        'fragments': json.dumps(page_fragments(soup, heading_style), ensure_ascii=False),
        'source_file': file_rel,
        'generated': bool(generated_front_matter and meta.get(generated_front_matter) is True),
    }


# Scrapes hyperlinks from rendered HTML of one page
def extract_links(soup, file_rel, from_link, base_url, page_index, route_base=''):
    cnt_tot = 0
    cnt_err = 0
    valid_links = []

    for link in soup.find_all('a', href=True):
        anchor_txt = canon_text(link.get_text(' '))
        if not anchor_txt:
            continue

        resolved = resolve_link(link['href'].strip(), file_rel, from_link, base_url, page_index, route_base)
        if resolved is None:
            continue
        to_link, fragment, target_exists = resolved
        # links to another section of the same page
        if to_link == from_link:
            continue
        if not target_exists:
            cnt_err += 1
        cnt_tot += 1
        context, start, end = get_link_context(link)
        # get_text(' ') puts spaces between inline tags ('( <code>!==</code> )'); use the text as it reads
        if 0 <= start < end and context[start:end].replace(' ', '') == anchor_txt.replace(' ', ''):
            anchor_txt = context[start:end]
        valid_links.append({
            'from_link': from_link,
            'to_link': to_link,
            'to_fragment': fragment,
            'anchor': anchor_txt,
            'context': context,
            'context_start': start,
            'context_end': end,
            'target_exists': target_exists,
            'heading': get_link_heading(link),
            'href': link['href'].strip(),
        })
    return valid_links, cnt_tot, cnt_err


# Scrapes hyperlinks and page metadata from a markdown source file
def all_href_in_file(file_dir, content_root, base_url, page_index, route_base='', strip_number_prefix=False,
                     heading_style='github', drop_blocks=(), generated_front_matter=None):
    meta, body = read_source(file_dir)
    # redirect stubs are generated placeholders: no page record, and their one link is not human-written
    if not is_page(file_dir, meta) or is_redirect_stub(meta):
        return [], None, 0, 0
    file_rel = os.path.relpath(file_dir, content_root).replace(os.sep, '/')
    from_link = page_path(file_dir, content_root, meta, route_base, strip_number_prefix)
    soup = BeautifulSoup(render_source(body, drop_blocks), 'html.parser')
    page = page_record(from_link, meta, soup, file_rel, heading_style, generated_front_matter)
    # pages written directly in HTML are not scraped but are still valid landing pages
    if not file_dir.lower().endswith(SOURCE_EXT):
        return [], page, 0, 0
    links, cnt_tot, cnt_err = extract_links(soup, file_rel, from_link, base_url, page_index, route_base)
    return links, page, cnt_tot, cnt_err


# Retrieves directory of all source files in content_root with SOURCE_EXT extention
def all_pages_in_folder(content_root, exclude_dirs=(), extensions=SOURCE_EXT):
    source_files = []

    for dirpath, dirnames, filenames in os.walk(content_root):
        # prune files in exclude_dirs and hidden files before os.walk
        dirnames[:] = [d for d in dirnames if d.lower() not in exclude_dirs and not d.startswith('.')]
        for filename in filenames:
            if filename.lower().endswith(extensions):
                source_files.append(os.path.join(dirpath, filename))
    return sorted(source_files)


# Scrapes hyperlinks (and page metadata) from all source files of a website
def all_href_in_site(content_root, base_url, route_base='', exclude_dirs=(), strip_number_prefix=False,
                     heading_style='github', drop_blocks=(), generated_front_matter=None):
    cnt_tot, cnt_err = 0, 0

    page_files = all_pages_in_folder(content_root, exclude_dirs, PAGE_EXT)
    page_index = build_page_index(page_files, content_root, route_base, strip_number_prefix)
    stubs = redirect_stub_paths(page_files, content_root, route_base, strip_number_prefix)
    valid_links, pages = [], {}

    for file_dir in page_files:
        r, page, t, e = all_href_in_file(file_dir, content_root, base_url, page_index, route_base,
                                         strip_number_prefix, heading_style, drop_blocks, generated_front_matter)
        for link in r:
            link['to_redirect_stub'] = link['to_link'] in stubs
        valid_links.extend(r)
        if page is not None:
            pages.setdefault(page['path'], page)
        cnt_tot += t
        cnt_err += e
    print(f"{cnt_err} out of {cnt_tot} had invalid target link")
    return valid_links, list(pages.values())


def collect_site(site: str):
    """Scrapes a site in SITES and writes data/{site}_links.csv and data/{site}_pages.csv"""
    links, pages = all_href_in_site(**scrape_params(site))
    links_df = pd.DataFrame(data=links, columns=LINK_COLUMNS)
    pages_df = pd.DataFrame(data=pages, columns=PAGE_COLUMNS)
    links_df.to_csv(links_csv(site), index=False)
    pages_df.to_csv(pages_csv(site), index=False)
    return links_df, pages_df


def main():
    parser = argparse.ArgumentParser(description='Scrape hyperlinks and page metadata from website sources.')
    # no `choices`: argparse rejects an empty positional list when it has choices (python < 3.12)
    parser.add_argument('sites', nargs='*', help=f'any of {", ".join(SITES)} (default: all)')
    args = parser.parse_args()
    unknown = set(args.sites) - set(SITES)
    if unknown:
        parser.error(f'unknown site(s) {sorted(unknown)}, expected any of {list(SITES)}')
    for site in args.sites or SITES:
        print(f'== {site}')
        links_df, pages_df = collect_site(site)
        print(f'{len(links_df)} links, {len(pages_df)} pages -> {links_csv(site)}, {pages_csv(site)}')


if __name__ == '__main__':
    main()
