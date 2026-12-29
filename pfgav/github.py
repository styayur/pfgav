# SPDX-License-Identifier: AGPL-3.0-only
"""Anonymous, bounded GitHub reads. No environment credentials or cross-origin redirects."""

import json
import re
import time
from threading import Lock
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import __version__

API = "https://api.github.com"
UNCHANGED = object()
ETAG = re.compile(r'(?:W/)?"[a-f0-9]{32,64}"')
PROBLEMS = {
    "budget", "rate_limit", "restricted", "unavailable", "network",
    "incomplete", "identity", "scope", "redirect",
}


class Unavailable(Exception):
    """Only these public reason codes cross the transport boundary."""

    def __init__(self, reason):
        self.reason = reason if reason in PROBLEMS else "incomplete"
        super().__init__(self.reason)


class _SameResource(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # Repository transfers and renames require identity review.


def request(path, etag):
    headers = {"User-Agent": f"pfgav/{__version__}", "Accept": "application/vnd.github+json"}
    if etag:
        headers["If-None-Match"] = etag
    try:
        with build_opener(_SameResource()).open(Request(API + path, headers=headers), timeout=8) as reply:
            body = reply.read(8 * 1024**2 + 1)
            if len(body) > 8 * 1024**2:
                raise Unavailable("incomplete")
            return json.loads(body), reply.headers.get("ETag")
    except HTTPError as exc:
        with exc:
            if exc.code == 304 and etag:
                return UNCHANGED, exc.headers.get("ETag", etag)
            if exc.code == 429 or (exc.code == 403 and (
                    exc.headers.get("X-RateLimit-Remaining") == "0" or "Retry-After" in exc.headers)):
                raise Unavailable("rate_limit") from None
            if exc.code in (401, 403, 451):
                raise Unavailable("restricted") from None
            if 300 <= exc.code < 400:
                raise Unavailable("redirect") from None
            if exc.code in (408, 500, 502, 503, 504):
                raise Unavailable("network") from None
            raise Unavailable("unavailable") from None
    except (ValueError, RecursionError):
        raise Unavailable("incomplete") from None
    except (HTTPException, OSError):
        raise Unavailable("network") from None


class GitHub:
    def __init__(self, budget=60, transport=request):
        if type(budget) is not int or not 1 <= budget <= 10_000:
            raise ValueError("budget must be between 1 and 10000")
        self.budget, self.transport = budget, transport
        self.requests = self.reused = self.conditional = self.retries = 0
        self.outages = 0
        self.stopped = None
        self._lock = Lock()

    def counters(self):
        with self._lock:
            return self.requests, self.reused, self.conditional, self.retries

    def get(self, path, etag=None):
        if etag is not None and (not isinstance(etag, str) or not ETAG.fullmatch(etag)):
            raise ValueError("invalid validator")
        for attempt in range(2):
            with self._lock:
                if self.stopped:
                    raise Unavailable(self.stopped)
                if self.requests >= self.budget:
                    raise Unavailable("budget")
                self.requests += 1
                self.conditional += int(etag is not None)
                self.retries += attempt
            try:
                body, tag = self.transport(path, etag)
                with self._lock:
                    self.outages = 0
                    if body is UNCHANGED:
                        if not etag or tag != etag:
                            raise Unavailable("incomplete")
                        self.reused += 1
                return body, tag if isinstance(tag, str) and ETAG.fullmatch(tag) else None
            except Unavailable as exc:
                with self._lock:
                    if exc.reason != "network":
                        self.outages = 0
                    elif attempt:
                        self.outages += 1
                    if exc.reason == "rate_limit" or self.outages >= 3:
                        self.stopped = self.stopped or exc.reason
                if attempt or exc.reason != "network":
                    raise
                time.sleep(0.25)
