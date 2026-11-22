from datetime import date


def _parse_portal_date(text: str) -> date:
    from datetime import datetime
    return datetime.strptime(text.strip().title(), "%d-%b-%Y").date()
