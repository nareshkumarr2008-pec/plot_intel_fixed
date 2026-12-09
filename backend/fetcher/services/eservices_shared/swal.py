"""Read and dismiss SweetAlert2 modals shown by the new eservices.tn.gov.in UI."""


def read_and_dismiss_swal(page) -> str:
    """If a SweetAlert2 modal is visible, return its text and click OK; else ''."""
    try:
        popup = page.locator(".swal2-popup:visible").first
        if not popup.count():
            return ""
        text = ""
        for sel in (".swal2-html-container", "#swal2-html-container", ".swal2-title"):
            loc = popup.locator(sel).first
            if loc.count():
                t = (loc.inner_text() or "").strip()
                if t:
                    text = t
                    break
        btn = popup.locator("button.swal2-confirm").first
        if btn.count():
            try:
                btn.click(timeout=3000)
            except Exception:
                pass
        return text
    except Exception:
        return ""
