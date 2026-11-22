def _select_by_code_when_ready(select_locator, code: str, timeout: int = 15000) -> None:
    """Same cascade-tolerant wait as _select_when_ready, keyed on the exact
    internal value code (from the harvested hierarchy) instead of live
    label-text search - skips the text-matching entirely once we already
    know the code, since the frontend picked this option from that same
    harvested data."""
    option_locator = select_locator.locator(f'option[value="{code}"]')
    option_locator.wait_for(state="attached", timeout=timeout)
    select_locator.select_option(value=code)
