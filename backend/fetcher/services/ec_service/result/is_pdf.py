def _is_pdf(resp) -> bool:
    try:
        ctype = (resp.headers.get("content-type") or "").lower()
        disp = (resp.headers.get("content-disposition") or "").lower()
    except Exception:
        return False
    return "application/pdf" in ctype or ".pdf" in disp
