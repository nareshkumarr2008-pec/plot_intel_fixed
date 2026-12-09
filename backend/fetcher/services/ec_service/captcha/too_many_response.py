from ..result.read_availability_popup import _dismiss_ok
from .detach_dialog import _detach_dialog


def _too_many_response(page, on_dialog, message: str) -> dict:
    """TNREGINET refuses to show an EC with too many schedules on screen."""
    print(f"[ec] TNREGINET: {message}", flush=True)
    _detach_dialog(page, on_dialog)
    _dismiss_ok(page)
    return {"status": "too_many", "message": message}
