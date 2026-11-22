import re


def _name_key(s: str) -> str:
    # Original English matching - unchanged.
    s = re.sub(r"\(.*?\)", " ", (s or "").lower())
    s = re.sub(r"[^a-z]", "", s).replace("y", "i")          # Vilathuppatty ~ Vilathuppatti
    return re.sub(r"(.)\1+", r"\1", s)                     # Illuppur ~ Iluppur
