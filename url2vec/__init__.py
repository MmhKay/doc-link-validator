"""URL2Vec: detecting human-made link/target mismatches (mislinks) in documentation sites.

Pipeline stages (each is also a CLI, see README):
    collect     scrape hyperlinks + page metadata from website source   (url2vec.collect)
    mine        mine real mislink fixes from the sites' commit history   (url2vec.mining)
    preprocess  clean links, generate mislinks, split into datasets      (url2vec.preprocess)
    candidates  candidate targets of a link, for the comparison model    (url2vec.candidates)

The model compares a link's own target with candidate targets (02_model_finetuning.ipynb; not built yet). The earlier
one-pair model (one link and target at a time, steps 1-2) is archived in url2vec/archive/pairwise/ as the baseline.
"""
