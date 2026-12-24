import base64
import re

from playwright.sync_api import TimeoutError as PWTimeout

from core.errors import FetchError

from ..browser.debug import _debug

_FIND_CAPTCHA_JS = """() => {
  const inputs = [...document.querySelectorAll('input')];
  const input = inputs.find(i => /captcha/i.test(i.placeholder || '') && i.offsetParent !== null)
    || inputs.find(i => /captcha/i.test(i.placeholder || ''));
  let el = input;
  for (let up = 0; up < 5 && el; up++) {
    el = el.parentElement;
    if (!el) break;
    const c = el.querySelector('img[src*="captcha" i], canvas, img:not([src*="logo" i]):not([src*="emblem" i])');
    if (c && c !== input) {
      c.setAttribute('data-pc-captcha', '1');
      return true;
    }
  }
  return false;
}"""

_CAPTCHA_DRAWN_JS = """(sel) => {
  const c = document.querySelector(sel);
  if (!c || c.offsetParent === null) return false;
  if (parseFloat(getComputedStyle(c).opacity || '1') < 0.9) return false;
  if (c.tagName === 'IMG') return !!(c.complete && c.naturalWidth > 0);
  if (c.tagName === 'CANVAS') {
    try {
      const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      let minL = 999, maxL = -1;
      for (let i = 0; i < d.length; i += 16) {
        if (d[i + 3] > 0) {
          const l = d[i] + d[i + 1] + d[i + 2];
          if (l < minL) minL = l;
          if (l > maxL) maxL = l;
          if (maxL - minL > 30) return true;
        }
      }
      return false;
    } catch {
      return true;
    }
  }
  return true;
}"""


def _wait_captcha_drawn(page, selector: str, timeout: int = 12000) -> bool:
    """Wait until the target captcha <img> or <canvas> is opaque and has drawn pixels."""
    try:
        page.wait_for_function(_CAPTCHA_DRAWN_JS, arg=selector, timeout=timeout)
        return True
    except Exception:
        return False


def _captcha_image(page):
    box = page.get_by_placeholder(re.compile(r"captcha", re.I)).first
    try:
        box.wait_for(state="visible", timeout=8000)
    except PWTimeout:
        raise FetchError(f"The GI Viewer login shows no captcha box; the page may have changed. "
                         f"Debug: {_debug('no_captcha')}", 502)
    # The captcha picture is an <img> or <canvas> near the input in the login form.
    shot = page.evaluate(_FIND_CAPTCHA_JS)
    if shot and not _wait_captcha_drawn(page, "[data-pc-captcha='1']", timeout=10000):
        # First-open fetch can lag or miss #loginModal's shown hook: trigger a refresh once and wait again.
        try:
            ref = page.locator("#publicRefreshCaptcha").first
            if ref.count() and ref.is_visible():
                ref.click(timeout=2000)
                page.wait_for_timeout(400)
                _wait_captcha_drawn(page, "[data-pc-captcha='1']", timeout=8000)
        except Exception:
            pass
    loc = page.locator("[data-pc-captcha='1']").first if shot else box.locator("xpath=..")
    try:
        return "data:image/png;base64," + base64.b64encode(loc.screenshot(timeout=8000)).decode()
    except Exception:
        raise FetchError(f"The GI Viewer captcha image could not be read. Debug: {_debug('captcha_shot')}", 502)
