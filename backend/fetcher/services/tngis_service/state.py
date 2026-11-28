"""The one TNGIS Playwright session: modules mutate S in place and run browser work on EXEC."""
import threading
from concurrent.futures import ThreadPoolExecutor

EXEC = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tngis")   # Playwright objects stay in this thread
S: dict = {"pw": None, "browser": None, "context": None, "page": None, "logged_in": False,
           "login_at": 0.0, "captured": {}}
LOCK = threading.Lock()
