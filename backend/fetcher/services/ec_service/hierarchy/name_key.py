import re

from services.eservices_shared.name_key import _name_key as _spelling_key


def _name_key(s: str) -> str:
    """Spelling- and transliteration-insensitive key for an English place name, ignoring bracketed parts."""
    t = re.sub(r"\(.*?\)", " ", (s or "").lower())
    for a, b in (("zh", "l"), ("oo", "u"), ("ee", "i"), ("aa", "a"), ("th", "t"), ("dh", "d"), ("sh", "s")):
        t = t.replace(a, b)
    k = _spelling_key(t)
    return re.sub(r"(.)\1+", r"\1", k.replace("nb", "mb").replace("np", "mp"))


_STOP_FOLD = str.maketrans("gbcd", "kpst")


def _phonetic_key(s: str) -> str:
    """Tamil stop/sibilant-folded key (k~g, p~b, t~d, s~ch~c) for village name matching."""
    t = _name_key(s).replace("ch", "s").translate(_STOP_FOLD)
    return re.sub(r"(.)\1+", r"\1", t)


def _ae_key(s: str) -> str:
    """Phonetic key that also folds short a~e shifts (Gathelrev ~ Kethalrev)."""
    return re.sub(r"(.)\1+", r"\1", _phonetic_key(s).replace("e", "a"))
