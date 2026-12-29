# SPDX-License-Identifier: AGPL-3.0-only
"""Serve a validated local public audit on IPv4 loopback. No write API."""

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore

from . import core, portfolio, praxis


ROOT = Path(__file__).resolve().parent
ASSETS = {
    "/": ("text/html", ROOT / "web/index.html"),
    "/app.css": ("text/css", ROOT / "web/app.css"),
    "/app.js": ("text/javascript", ROOT / "web/app.js"),
    "/policies": ("application/json", ROOT / "specification.json"),
}


def public_view(data):
    """Project validated records for display without changing the CLI cache."""
    def select(record, fields):
        return {key: record[key] for key in fields.split() if key in record}

    def snapshot(item):
        result = select(item, "schema owner status observed_at policy budget requests conditional reused "
                              "cache_hit_pct retries elapsed_ms digest coverage governance assurance "
                              "external_blockers release_eligibility issues blockers gates pgi")
        result["repositories"] = [
            select(row, "name id archived source sha protected profile status reason")
            for row in item["repositories"]
        ]
        return result

    if data["schema"] != "pfgav-batch/1":
        return snapshot(data)
    result = select(data, "schema status requests budget digest stopped")
    result["results"] = [
        dict(select(item, "portfolio target repository_id profile limit"),
             snapshot=snapshot(item["snapshot"]) if item["snapshot"] is not None else None)
        for item in data["results"]
    ]
    return result


class LoopbackServer(ThreadingHTTPServer):
    """Bound idle connections and join request handlers before confirming close."""
    daemon_threads = False

    def __init__(self, *args):
        self.capacity = BoundedSemaphore(16)
        super().__init__(*args)

    def process_request(self, request, address):
        if not self.capacity.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            request.settimeout(1)
            super().process_request(request, address)
        except Exception:
            self.capacity.release()
            raise

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            self.capacity.release()

    def serve_forever(self, poll_interval=0.02):
        super().serve_forever(poll_interval)


def remediation_view(path):
    data = core.read_json(path)
    plan = praxis.validate(data.get("plan", data))
    records = []
    previous = None
    for r in data.get("events", []):
        praxis.require(r["previous"] == previous and type(r["at"]) is int
                       and isinstance(r["event"], str) and r["event"])
        previous = praxis.digest(r)
        records.append({k: r[k] for k in ("event", "at", "number", "reason") if k in r})
    return dict(plan=plan, events=records, state=records[-1]["event"] if records else "PREVIEW")


def server(snapshot: Path, port: int = 8765, remediation: Path | None = None) -> ThreadingHTTPServer:
    """Return a loopback-only server. A zero port selects an available port."""

    class Viewer(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # Do not log local request paths.

        def reply(self, status, body=b"", mime="text/plain"):
            self.send_response(status)
            self.send_header("Content-Type", f"{mime}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'self'; "
                "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def send_error(self, code, *args, **kwargs):
            self.reply(code)

        def do_GET(self):
            host = f"127.0.0.1:{self.server.server_port}"
            if (self.headers.get_all("Host") != [host]
                    or self.headers.get("Origin", f"http://{host}") != f"http://{host}"
                    or self.headers.get("Sec-Fetch-Site", "none") not in ("same-origin", "none")):
                return self.reply(HTTPStatus.FORBIDDEN)
            if self.path in ASSETS:
                mime, path = ASSETS[self.path]
                try:
                    body = path.read_bytes()
                except OSError:
                    return self.reply(HTTPStatus.SERVICE_UNAVAILABLE)
                return self.reply(HTTPStatus.OK, body, mime)
            if self.path == "/remediation":
                if remediation is None:
                    return self.reply(HTTPStatus.NO_CONTENT)
                try:
                    body = json.dumps(remediation_view(remediation)).encode()
                except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
                    return self.reply(HTTPStatus.UNPROCESSABLE_ENTITY)
                return self.reply(HTTPStatus.OK, body, "application/json")
            if self.path != "/snapshot":
                return self.reply(HTTPStatus.NOT_FOUND)
            try:
                result = public_view(portfolio.load(snapshot))
            except FileNotFoundError:
                return self.reply(HTTPStatus.NO_CONTENT)
            except PermissionError:
                return self.reply(HTTPStatus.FORBIDDEN)
            except (OSError, ValueError, KeyError, TypeError):
                return self.reply(HTTPStatus.UNPROCESSABLE_ENTITY)
            self.reply(HTTPStatus.OK, json.dumps(result).encode(), "application/json")

        do_HEAD = do_GET

    return LoopbackServer(("127.0.0.1", port), Viewer)


def serve(snapshot: Path, port: int = 8765, remediation: Path | None = None) -> None:
    with server(snapshot, port, remediation) as viewer:
        print(f"PFGAV http://127.0.0.1:{viewer.server_port}/  (Ctrl+C to stop)", flush=True)
        try:
            viewer.serve_forever()
        except KeyboardInterrupt:
            pass
