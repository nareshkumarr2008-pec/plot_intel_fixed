"""_wait_for_cascade: wait until a dependent dropdown changes its option count."""


def _wait_for_cascade(page, select_locator, previous_count: int, timeout_ms: int = 15000) -> None:
    page.wait_for_function(
        """([el, prev]) => el.options.length !== prev""",
        arg=[select_locator.element_handle(), previous_count],
        timeout=timeout_ms,
    )
