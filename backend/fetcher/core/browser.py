"""Playwright start-up and resilient navigation for a search session."""
import ipaddress
import socket
import time
from typing import Callable

from playwright.sync_api import Browser, Page, Playwright, sync_playwright

from core.errors import FetchError

# Disable Chromium's built-in async DNS so it uses the OS resolver (avoids ERR_NAME_NOT_RESOLVED on NAT64/mobile hotspots).
DNS_SAFE_ARGS = ["--disable-features=AsyncDns"]
NAT64_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")
_HOST_RULE_CACHE: dict[str, tuple[float, str | None]] = {}
_HOST_RULE_TTL_S = 300.0
_HOST_RULE_FAIL_TTL_S = 30.0

TRANSIENT_GOTO_ERRORS = (
    "ERR_NAME_NOT_RESOLVED",
    "ERR_CONNECTION_TIMED_OUT",
    "ERR_CONNECTION_RESET",
    "ERR_NETWORK_CHANGED",
    "ERR_TIMED_OUT",
    "ERR_ADDRESS_UNREACHABLE",
)


def _can_connect(addr: str, family: int, port: int = 443, timeout: float = 1.5) -> bool:
    """Return True if a TCP connection to `(addr, port)` succeeds within `timeout` seconds."""
    try:
        with socket.socket(family, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((addr, port))
        return True
    except OSError:
        return False


def _nat64_prefix() -> ipaddress.IPv6Network:
    """Detect an active DNS64/NAT64 /96 prefix, defaulting to RFC 6052 well-known 64:ff9b::/96."""
    for probe in ("ipv4only.arpa", "eservices.tn.gov.in"):
        try:
            for _, _, _, _, sockaddr in socket.getaddrinfo(probe, 443, socket.AF_INET6, socket.SOCK_STREAM):
                ip = ipaddress.IPv6Address(sockaddr[0])
                net = ipaddress.IPv6Network((int(ip) & ~((1 << 32) - 1), 96))
                if net == NAT64_PREFIX or probe == "ipv4only.arpa":
                    return net
        except OSError:
            continue
    return NAT64_PREFIX


def _nat64_rule_for_host(host: str) -> str | None:
    """When IPv4 for `host` is unreachable but NAT64 IPv6 works, return a Chromium MAP host rule."""
    now = time.monotonic()
    cached = _HOST_RULE_CACHE.get(host)
    if cached and cached[0] > now:
        return cached[1]
    try:
        infos = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return None
    v6_addrs = [r[4][0] for r in infos if r[0] == socket.AF_INET6]
    v4_addrs = [r[4][0] for r in infos if r[0] == socket.AF_INET]
    if any(_can_connect(addr, socket.AF_INET6) for addr in v6_addrs) or any(
        _can_connect(addr, socket.AF_INET) for addr in v4_addrs
    ):
        _HOST_RULE_CACHE[host] = (now + _HOST_RULE_TTL_S, None)
        return None
    prefix = _nat64_prefix()
    for ipv4 in v4_addrs:
        nat64_ip = str(ipaddress.IPv6Address(int(prefix.network_address) | int(ipaddress.IPv4Address(ipv4))))
        if _can_connect(nat64_ip, socket.AF_INET6):
            rule = f"MAP {host} [{nat64_ip}]"
            print(f"[browser] IPv4 unreachable for {host}; using NAT64 ({nat64_ip})", flush=True)
            _HOST_RULE_CACHE[host] = (now + _HOST_RULE_TTL_S, rule)
            return rule
    _HOST_RULE_CACHE[host] = (now + _HOST_RULE_FAIL_TTL_S, None)
    return None


def chromium_launch_args(*hosts: str) -> list[str]:
    """Return Chromium launch flags (OS DNS + dynamic NAT64 mapping when IPv4 is unreachable)."""
    args = list(DNS_SAFE_ARGS)
    rules = [r for h in dict.fromkeys(hosts) if h and (r := _nat64_rule_for_host(h))]
    if rules:
        args.append(f"--host-resolver-rules={', '.join(rules)}")
    return args


def is_transient_goto_error(err: Exception) -> bool:
    """Return True when a Playwright goto exception is a transient DNS or network failure."""
    msg = str(err)
    return any(code in msg for code in TRANSIENT_GOTO_ERRORS)


def goto_with_retry(page: Page, url: str, *, timeout: int = 60000, attempts: int = 3, delay_s: float = 1.5, tag: str = ""):
    """Navigate to `url`, retrying transient DNS/network errors before failing."""
    for attempt in range(1, attempts + 1):
        try:
            return page.goto(url, timeout=timeout)
        except Exception as e:
            if attempt >= attempts or not is_transient_goto_error(e):
                raise
            prefix = f"[{tag}] " if tag else ""
            reason = str(e).splitlines()[0] if str(e) else type(e).__name__
            print(f"{prefix}navigation attempt {attempt}/{attempts} failed ({reason}); retrying in {delay_s}s", flush=True)
            time.sleep(delay_s)


def open_session_browser(state: dict, launch: Callable[[Playwright], Browser], **context_options) -> Page:
    """Start Playwright, a browser, a context and a page, storing each in `state` as soon as it exists."""
    # Storing each object immediately lets session_store.close_session release a half-started browser.
    try:
        state["playwright"] = sync_playwright().start()
        state["browser"] = launch(state["playwright"])
        state["context"] = state["browser"].new_context(**context_options)
        state["page"] = state["context"].new_page()
    except Exception as e:
        raise FetchError(f"Could not start the browser: {e}", 500)
    return state["page"]
