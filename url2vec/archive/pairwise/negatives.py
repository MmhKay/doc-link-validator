"""Redirect to the live url2vec.negatives: the archived modules import it relatively (`from . import negatives`) and stay
byte-identical to what produced the saved runs. This module is replaced by url2vec.negatives itself."""
import sys

from url2vec import negatives as _live

sys.modules[__name__] = _live
