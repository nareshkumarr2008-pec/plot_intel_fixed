from .m_per_deg import _m_per_deg


def _deg(m, lat):
    """metres -> degrees (average of lat/lon scale; good enough for 50–500 m buffers)."""
    a, b = _m_per_deg(lat)
    return m / ((a + b) / 2)
