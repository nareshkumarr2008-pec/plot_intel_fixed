import time

from core.errors import FetchError

from ..save_debug_screenshot import _save_debug_screenshot
from .is_pdf import _is_pdf


def _grab_ec_pdf(page, context, download_link, pdf_path: str, wait_s: int = 45) -> str:
    """Click "Click here" and save the EC PDF, whichever way TNREGINET sends it.

    TNREGINET opens the EC in a new tab. Headless Chromium turns that into a
    download, but a VISIBLE Chrome (PLAYWRIGHT_HEADLESS=false) shows the PDF in
    its built-in viewer, so no "download" event ever fires. So we listen for
    three things at once: a download, a PDF response on any tab, or a new tab
    whose URL we can fetch ourselves with the same session cookies.
    """
    downloads, pdf_responses, popups = [], [], []
    on_download = lambda d: downloads.append(d)
    on_response = lambda r: pdf_responses.append(r) if _is_pdf(r) else None
    on_page = lambda p: (popups.append(p), p.on("download", on_download))

    page.on("download", on_download)
    context.on("response", on_response)
    context.on("page", on_page)
    try:
        download_link.click()
        deadline = time.time() + wait_s
        while time.time() < deadline:
            if downloads:
                downloads[0].save_as(pdf_path)
                return "download"
            for r in pdf_responses:
                try:
                    body = r.body()
                    if body[:4] == b"%PDF":
                        open(pdf_path, "wb").write(body)
                        return "pdf viewer"
                except Exception:
                    pass
            page.wait_for_timeout(500)

        # Last try: fetch the new tab's URL ourselves (same cookies).
        for p in popups:
            url = p.url or ""
            if url.startswith("http"):
                try:
                    r = context.request.get(url, timeout=30000)
                    body = r.body()
                    if body[:4] == b"%PDF":
                        open(pdf_path, "wb").write(body)
                        return "refetched tab"
                except Exception as e:
                    print(f"[ec] refetch of {url} failed: {e}", flush=True)

        # Nothing worked: explain what we saw.
        shots = [_save_debug_screenshot(page, "no_download_after_click")]
        for i, p in enumerate(popups):
            try:
                shots.append(_save_debug_screenshot(p, f"ec_new_tab_{i}"))
            except Exception:
                pass
        tabs = ", ".join((p.url or "(blank)") for p in popups) or "none"
        print(f"[ec] no PDF. new tabs: {tabs}", flush=True)
        if not popups:
            why = "clicking 'Click here' opened no new tab and started no download"
        else:
            why = f"a new tab opened ({tabs}) but it did not contain a PDF"
        raise FetchError(
            f"EC search worked, but {why}. Debug screenshots: {'; '.join(shots)}",
            502,
        )
    finally:
        for target, ev, fn in ((page, "download", on_download),
                               (context, "response", on_response),
                               (context, "page", on_page)):
            try:
                target.remove_listener(ev, fn)
            except Exception:
                pass
        for p in popups:
            try:
                p.close()
            except Exception:
                pass
