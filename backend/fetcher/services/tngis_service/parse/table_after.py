from .visible_table import _visible_table


def _table_after(page, heading):
    rows = _visible_table(page)
    return rows[:50]
