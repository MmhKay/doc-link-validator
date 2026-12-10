"""Redirect to the live url2vec.preprocess: the archived modules import it relatively (`from . import preprocess`) and stay
byte-identical to what produced the saved runs. This module is replaced by url2vec.preprocess itself."""
import sys

from url2vec import preprocess as _live

sys.modules[__name__] = _live
