"""Redirect to the live url2vec.collect: the archived modules import it relatively (`from . import collect`) and stay
byte-identical to what produced the saved runs. This module is replaced by url2vec.collect itself."""
import sys

from url2vec import collect as _live

sys.modules[__name__] = _live
