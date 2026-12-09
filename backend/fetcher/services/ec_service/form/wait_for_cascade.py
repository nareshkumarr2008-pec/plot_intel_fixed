def _wait_for_cascade(page, select_locator, previous_count: int, timeout_ms: int = 20000) -> None:
    """Wait until the dependent <select> finishes reloading with real options (not just cleared to 0/1)."""
    page.wait_for_function(
        """([el, prev]) => el.options.length > 1 && el.options.length !== prev""",
        arg=[select_locator.element_handle(), previous_count],
        timeout=timeout_ms,
    )
