"""Redirect to the live url2vec.sites: the archived modules import it relatively (`from . import sites`) and stay
byte-identical to what produced the saved runs. This module is replaced by url2vec.sites itself."""
import sys

from url2vec import sites as _live

sys.modules[__name__] = _live
