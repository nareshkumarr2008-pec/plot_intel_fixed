def _tamil_key(s: str) -> str:
    # Used ONLY when the searched name is written in Tamil (from a Tamil Patta):
    # துத்துக்குடி -> sound-alike key that also matches "Thuthugudi". See services/tamil.py.
    from services.tamil import match_key
    return match_key(s)
