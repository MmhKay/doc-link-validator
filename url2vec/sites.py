"""
Website parameters
  - content_root: folder holding the markdown source of the language to scrape
  - base_url: URL of the root page of the website
  - route_base: path the content is served under (ex. '/docs' for Docusaurus docs)
  - exclude_dirs: folders that are not published or are not pages
  - strip_number_prefix: True if the site generator drops ordering prefixes (ex. '01-intro.md' -> '/intro')
  - heading_style: how the generator turns a heading into its #fragment id ('github' or 'mdn')
  - generated_prefixes: page paths whose content is machine-generated (ex. API references); their links are not
                        human-authored so they are dropped in preprocessing
  - generated_front_matter: front matter key that marks a generated page (optional; Kubernetes: auto_generated: true);
                            links from these pages are dropped like those under generated_prefixes
  - drop_blocks: shortcode blocks removed with their content before a page is rendered (optional). GitLab's
                 {{< details >}} (tier/offering/status badges + a 'Links: Documentation' line) and {{< history >}}
                 ('Introduced in GitLab 16.8 with a feature flag named ...') are filled in from templates on almost
                 every page, so their links are very repetitive and say little about the link (see 01 notebook)
  - repo_url / repo_content_dir: upstream git repository and the folder in it that matches content_root
  - clone_filter / shallow_since: how much of the repository history to download for commit mining
"""
DATA_DIR = './data'

SITES = {
  'kubernetes': dict(
    content_root='./data/websites/kubernetes-website-main/content/en',
    base_url='https://kubernetes.io',
    route_base='',
    exclude_dirs={'includes', 'glossary'},
    generated_front_matter='auto_generated',
    strip_number_prefix=False,
    heading_style='github',
    generated_prefixes=(
      '/docs/reference/kubernetes-api',
      '/docs/reference/config-api',
      '/docs/reference/kubectl/generated',
      '/docs/reference/command-line-tools-reference/kube-',
    ),
    repo_url='https://github.com/kubernetes/website.git',
    repo_content_dir='content/en',
    clone_filter='blob:limit=512k',
    shallow_since=None,
  ),
  'mdn': dict(
    content_root='./data/websites/mdn-content-main/files/en-us',
    base_url='https://developer.mozilla.org',
    route_base='/en-us/docs',
    exclude_dirs=set(),
    strip_number_prefix=False,
    heading_style='mdn',
    generated_prefixes=(),
    repo_url='https://github.com/mdn/content.git',
    repo_content_dir='files/en-us',
    clone_filter='blob:limit=512k',
    shallow_since=None,
  ),
  'gitlab': dict(
    content_root='./data/websites/gitlab-master-doc/doc',
    base_url='https://docs.gitlab.com',
    route_base='',
    exclude_dirs=set(),
    strip_number_prefix=False,
    heading_style='github',
    generated_prefixes=('/api/graphql/reference',),
    drop_blocks=('details', 'history'),
    repo_url='https://gitlab.com/gitlab-org/gitlab.git',
    repo_content_dir='doc',
    # the GitLab monorepo is several GB, so only fetch recent commits without file contents (fetched on demand)
    clone_filter='blob:none',
    shallow_since='2023-01-01',
  ),
  'docker': dict(
    content_root='./data/websites/docker-docs-main/content',
    base_url='https://docs.docker.com',
    route_base='',
    exclude_dirs={'includes'},
    strip_number_prefix=False,
    heading_style='github',
    generated_prefixes=('/reference/api/extensions-sdk',),     # TypeDoc output of the Extensions SDK
    repo_url='https://github.com/docker/docs.git',
    repo_content_dir='content',
    clone_filter='blob:limit=512k',
    shallow_since=None,
  ),
}

# Parameters used by the scraper (url2vec.collect.all_href_in_site)
SCRAPE_KEYS = ('content_root', 'base_url', 'route_base', 'exclude_dirs', 'strip_number_prefix', 'heading_style',
               'drop_blocks', 'generated_front_matter')


def scrape_params(site: str) -> dict:
    return {k: SITES[site][k] for k in SCRAPE_KEYS if k in SITES[site]}


def links_csv(site: str) -> str:
    return f'{DATA_DIR}/{site}_links.csv'


def pages_csv(site: str) -> str:
    return f'{DATA_DIR}/{site}_pages.csv'


def mined_csv(site: str) -> str:
    return f'{DATA_DIR}/mined/{site}_mined.csv'


def repo_dir(site: str) -> str:
    return f'{DATA_DIR}/repos/{site}'
