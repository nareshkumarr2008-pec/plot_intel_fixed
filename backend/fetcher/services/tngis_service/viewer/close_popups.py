def _close_popups(page):
    """Close visible dialogs/parcel panels so viewer actions start from an unobstructed page."""
    try:
        page.keyboard.press("Escape")
        page.wait_for_timeout(150)
        page.evaluate("""() => {
          for (const el of document.querySelectorAll('button, span, i, a, div')) {
            if (el.offsetParent === null) continue;
            const t = (el.innerText || el.getAttribute('aria-label') || el.title || '').trim();
            const closeLike = /^(×|✕|x|close)$/i.test(t) ||
              el.classList.contains('btn-close') ||
              /(^|\\s)(close|modal-close)(-|\\s|$)/i.test(el.className || '');
            if (!closeLike) continue;
            const modal = el.closest('.modal, [role="dialog"], [class*="popup"], [class*="dialog"]');
            const panel = el.closest('div');
            const panelText = panel?.parentElement?.innerText || '';
            if (modal || /Land Parcel Information|Ownership Details|Guideline|FMB/i.test(panelText)) el.click();
            }
          }""")
        page.wait_for_timeout(500)
    except Exception:
        pass
