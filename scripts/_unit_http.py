"""The request an install step makes to its own daemon with the unit's capability in a header.

The capability must not leave this machine (garden#1711), and Python's default opener would let it:
it sends a loopback request through a configured `http_proxy`, and it follows a redirect with every
header still attached. So: no proxy, no redirect, and `is_loopback` for the caller to refuse any
other origin while it holds a capability. Standard library only.
"""

from __future__ import annotations

import ipaddress
import json
import urllib.error
import urllib.parse
import urllib.request


def is_loopback(origin: str) -> bool:
    """Does `origin` name this machine: `localhost` or a loopback address?"""
    try:
        host = urllib.parse.urlsplit(origin).hostname or ""
        return host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # urllib then raises the 3xx as an HTTPError


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def send(req: urllib.request.Request, *, timeout: float, secret: str = "") -> tuple[int, bytes]:
    """(status, body). `urllib.error.URLError` propagates when nothing answers.

    A redirect is answered as a 502 that says so: every caller takes a status under 400 as done.
    `secret` is blanked in the body where it stands as sent, so an answer that echoes the request does
    not print it."""
    try:
        with _OPENER.open(req, timeout=timeout) as res:
            status, raw = res.status, res.read()
    except urllib.error.HTTPError as err:
        status, raw = err.code, err.read()
    if 300 <= status < 400:
        return 502, json.dumps({"error": f"it answered with a redirect (HTTP {status}), which is not followed"}).encode()
    return status, raw.replace(secret.encode(), b"[unit capability]") if secret else raw
