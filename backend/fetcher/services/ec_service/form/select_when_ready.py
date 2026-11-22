import re


def _select_when_ready(select_locator, label_text: str, timeout: int = 15000) -> None:
    """Case-insensitive substring match against the live option text - the
    same proven fix already used by vptax/guideline_value/view_patta/fmb.
    Only safe here now that entry is via ?UserLocaleID=en, confirmed to
    render these dropdowns' option text in English rather than Tamil."""
    escaped = re.escape(label_text.strip())
    option_locator = select_locator.locator("option").filter(has_text=re.compile(escaped, re.IGNORECASE))
    option_locator.first.wait_for(state="attached", timeout=timeout)
    exact_text = option_locator.first.inner_text().strip()
    select_locator.select_option(label=exact_text)
