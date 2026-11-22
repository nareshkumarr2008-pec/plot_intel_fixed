def _wait_for_cascade(page, select_locator, previous_count: int, timeout_ms: int = 15000) -> None:
    """Waits until this <select>'s option count changes from previous_count,
    i.e. the AJAX cascade triggered by the parent selection has landed."""
    page.wait_for_function(
        """([el, prev]) => el.options.length !== prev""",
        arg=[select_locator.element_handle(), previous_count],
        timeout=timeout_ms,
    )
