# URL2Vec

Detecting **mislinks** (mismatched links) in documentation sites: hyperlinks that are not broken, but lead to a
different page than the one the author meant (ex. a link reading *"running a replicated stateful application"* that
points to the *stateless* application tutorial). Broken links are easy to find with a link checker; mislinks are not,
because the target exists. URL2Vec frames the problem as **natural language inference (NLI)**: does what the author
wrote around the link (premise) agree with where the link goes (hypothesis)? A small NLI cross-encoder
(`nli-deberta-v3-xsmall`, 70M parameters) is fine-tuned so the checker stays **light-weight enough to run on a
laptop**. It compares the link's own target with candidate targets nearby, so a flagged link comes with a suggested
fix.

```
premise:    Page "StatefulSets", section "What's next": For a walkthrough, see
            <<running a replicated stateful application>>.
hypothesis: The link "running a replicated stateful application" leads to the page
            "Run a Stateless Application Using a Deployment" (/docs/tasks/run-application/run-stateless-...).
            This page shows how to run an application using a Kubernetes Deployment object.
label:      MISLINK, type near_name  (a real mislink, fixed in kubernetes/website#17731)
```

## Approach

**Data** (`01_data_preprocessing.ipynb`). Links are scraped from the markdown source of four large open-source
documentation sites: Kubernetes, MDN, GitLab and Docker. Only links written by people are kept: generated
reference pages, template blocks and redirect stubs are left out (*Sources and what is left out of each site*). Each
link keeps the paragraph around it, the heading above it, and a description of every target page. Real mislinks are
mined from the sites' git history: a commit that keeps a link's text but changes its target. Every mined change was
read by hand and only fixes of mistakes count (*What counts as a mislink*): 128 real mislinks, a mistake repeated in
one commit counted once.

**Training on generated mislinks, evaluating on real ones** (*Preprocessing*, *A generator without tells*). Real
mislinks are too few to train on, so the model is trained on correct links and **generated mislinks**: the target of
a correct link replaced the ways real mistakes happen (a page with a similar name, a page with the same name
elsewhere, the target of a nearby link, a sibling, parent or child page, ...), in shares matched to the real ones.
Validation and test hold correct links and **real mislinks only**; the pages that contain a real mislink are kept out
of training. The model works at **page level**: #sections are removed from links and mistakes within one page are
left out (*Page level*), which leaves 116 real mislinks.

**Model** (`02_model_finetuning.ipynb`, `url2vec/comparison.py`). The model reads the text around the link once and
compares the link's own target with candidate targets (pages found by the anchor, related pages, the other links of
the page), checked in rounds of 3, up to 21. After each round it gives the probability that each target checked so far
is the one the author meant. A link is wrong because another target fits clearly better, not because its own fits
loosely, which vague but correct links often do. Each candidate attends to the saved encoding of the context, so
checking more candidates does not read the context again, and a stopping rule ends the check early when the answer is
clear. The first model, an NLI cross-encoder judging one (link, target) pair at a time (steps 1-2), is archived in
`url2vec/archive/pairwise/`.

**Evaluation** (*Metrics*). Mislinks are rare on a real site: 0.15% of links by the mined data. Evaluation weights
correct links so that mislinks have this rate, and measures:
- **PR-AUC** (main metric): how well real mislinks are ranked above correct links; a random ranking scores 0.0015;
- for the real mislinks caught, whether the suggestion is the fix;
- at the decision threshold, recall and the share of links flagged. The threshold catches 95% of the validation's
  real mislinks if that flags at most 10% of links, else 90%;
- a 90% interval for each, from a bootstrap stratified by label and site that counts the repeats of one mistake as
  one unit, and paired differences between models on the same resamples.

Every choice is made on validation; test was scored once, for the setup chosen, with every threshold from validation.

## Data at a glance

Page-level data (`data/processed_plausible`); full counts and per-site statistics in `01_data_preprocessing.ipynb`.

| site | correct links kept | real mislinks |
|---|---|---|
| Kubernetes | 6,496 | 12 |
| MDN | 45,969 | 66 |
| GitLab | 22,609 | 26 |
| Docker | 3,755 | 12 |
| **total** | **78,829** | **116** |

Training: 62,953 correct links and 55,891 generated mislinks. Validation: 7,535 correct links and 57 real mislinks.
Test: 8,390 correct links and 59 real mislinks.

## Experiments

1. **Pretrained NLI models without fine-tuning** (one-pair model, archived).
2. **Fine-tuning** (one-pair model, archived): `nli-deberta-v3-xsmall` is best for its size and speed.
3. **Comparing with candidates**: scoring candidate targets with the step-2 model showed that comparing helps, which
   led to the comparison model, trained on one L4 GPU (about 6 hours) and compared with two baselines on the same
   candidate lists: the one-pair model retrained on the same data (**baseline 2**), and the word overlap between the
   link and each target (**word similarity**).

## Results

Test (8,449 links, 59 real mislinks), thresholds from validation (`02_model_finetuning.ipynb`, *Results on test*):

| model | PR-AUC (90% interval) | recall | links flagged | right fix / caught |
|---|---|---|---|---|
| word similarity | 0.006 (0.004-0.013) | 98% | 66% | 26 / 58 |
| baseline 2 (one pair at a time) | 0.041 (0.025-0.091) | 88% | 26% | 26 / 52 |
| **comparison model** | **0.176 (0.105-0.270)** | **83%** | **20%** | **31 / 49** |

- **The comparison model ranks real mislinks far better** than judging one pair at a time (PR-AUC +0.135, 90%
  interval +0.073 to +0.206) and than word overlap, and suggests the right fix more often. Validation gave the same
  PR-AUC (0.173).
- **Its gain is at the top of the ranking.** Catching a third of the real mislinks, it flags 0.3% of links and 1 in 6
  flagged is real; baseline 2 flags 1.5%, 1 in 30.
- **Not usable at high recall.** Near 90% recall both models flag a fifth to a third of all links, and at equal
  recall on test their flag rates are the same. A checker for a live site would work at high precision instead.
- **The false alarms are the model's errors.** A hand review of 50 random false alarms found no missed mislink (40
  fine, 10 unsure); 63% of the false alarms are links that pointed to a #section, the information page level removed.

## Usage

```bash
python -m venv .venv && source .venv/bin/activate
pip install torch            # not in requirements.txt: Colab Enterprise has its own CUDA build; pick yours at pytorch.org
pip install -r requirements.txt
```

The website sources go in `data/websites/` (sources and folders in `01_data_preprocessing.ipynb`). Every stage is a
command, run from the repository root, and is also walked through in the notebooks:

```bash
python -m url2vec.collect                          # 1. data/{site}_links.csv, data/{site}_pages.csv  (~2 min)
python -m url2vec.mining clone                     # 2. partial clones of the docs repos into data/repos/ (~2 GB)
python -m url2vec.mining mine                      #    data/mined/{site}_mined.csv                    (~3.5 h)
python -m url2vec.preprocess                       # 3. data/processed/ (random generator, steps 1-2)  (~30 s)
python -m url2vec.preprocess --pick plausible --page-level --out-dir data/processed_plausible   # the model's data (~3 min)
python -m url2vec.candidates build                 # 4. candidate lists, data/candidates/retriever_v1/  (~30 min)
python -m url2vec.comparison train --run-name comparison_xsmall   # 5. models/{run}/, results/{run}/   (GPU)
python -m url2vec.comparison baseline              #    baseline 2 on the same candidate lists
python -m url2vec.comparison lexical               #    the word-similarity baseline
python -m url2vec.comparison compare comparison_xsmall   # 6. the comparison on validation
python -m url2vec.comparison test                  # 7. the one look at test
```

The archived one-pair model still runs (how and why: `url2vec/archive/pairwise/README.md`).

### Training on a GPU

Full training needs a CUDA GPU. It ran on Google Cloud: the code and data are uploaded to a Cloud Storage bucket as
one bundle, and `cloud/queue.sh submit configs/jobs/comparison.sh` queues the job on a Compute Engine L4 that starts
when one frees up, saves the results to the bucket and deletes its VM (`02_model_finetuning.ipynb`, *Running on a
GPU*, *Queued runs on Compute Engine*). Colab Enterprise works too (*Running on Colab Enterprise*).

## Repository layout

```
url2vec/
  sites.py        website + repository parameters (SITES)
  collect.py      scrape links (with the text around them and the heading above) and page metadata from website sources
  mining.py       mine real mislink fixes from the sites' git history
  negatives.py    generate mislinks (pluggable strategies)
  preprocess.py   clean, enrich, split, add generated + mined mislinks -> data/processed/
  candidates.py   candidate targets of a link (searches by the anchor, related pages) and the candidate lists
  comparison.py   the comparison model: training, stopping rule, baselines, comparisons, test
  realism.py      how much generated mislinks look like real ones
  nli.py          format a link's context and target as text, at different levels of context
  archive/pairwise/  the one-pair model of steps 1-2 (trainer, checker, configs, notebook): the baseline
configs/jobs/                job scripts for cloud/queue.sh (comparison.sh: training; comparison_test.sh: test)
data/mined/                  mined relinks and the hand review of which are mistakes
data/model_audit/            hand review of 50 random false alarms of the comparison model
cloud/queue.sh               queue a training job on a Compute Engine L4 (cloud/startup.sh runs it on the VM)
01_data_preprocessing.ipynb  collection, mining, preprocessing, mislink generation, candidate sets: choices, reasons and data
02_model_finetuning.ipynb    the comparison model: design, decisions, results, discussion, limitations; running on a GPU
```

## Limitations

The full list, with the discussion, is in `02_model_finetuning.ipynb` (*Discussion*, *Limitations*).

- All training mislinks are generated; the model learns the generator's idea of a mistake. Real mislinks are few (57
  in validation, 59 in test), so the intervals are wide.
- Which mined changes are mistakes, and which target is right, was judged by one reviewer, and is often a judgement
  that depends on the page and the site's style rather than a rule.
- The model sees a title, a path and a one-line summary of each target, not its content or its sections.
- The real mislink rate (0.15%) is a lower bound: only mislinks that were noticed and fixed count.
- Validation thresholds do not carry over exactly to test: they catch 83% of the real mislinks, not 90%.
- Pages generated at build time (ex. Docker CLI reference from `_vendor` YAML) are not in the source, so links to
  them count as broken and are dropped.

**Future work:** describe targets with their content and the section the link points to, allow more than one
acceptable target, evaluate at high precision, train on real mistakes, and test on a site not seen in training.
