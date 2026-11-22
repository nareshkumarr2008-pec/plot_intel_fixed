"""Rate-limit / diagnostics state shared by be_gentle, diag_summary and rate_limited."""
import os


# eservices.tn.gov.in rate-limits by IP (HTTP 429 "Too Many Requests", confirmed live): once
# limited it serves an error page instead of landform.js, so the dropdowns never fill.
RATE_LIMIT_MSG = ("eservices.tn.gov.in is refusing requests from this internet connection right now "
                  "(HTTP 429 – too many requests). Wait 30–60 minutes and try again.")
_rate_hits: dict[int, int] = {}


BLOCK_TYPES = tuple(t for t in os.environ.get("ESERVICES_BLOCK", "").replace(" ", "").split(",") if t)
_diag: dict = {}
