# SPDX-License-Identifier: AGPL-3.0-only
"""Time the entire M09 drill, including a real TCP refusal. Use an installed wheel."""

import errno
import http.client
import json
from pathlib import Path
import socket
import sys
from threading import Thread
import time

from pfgav import core, gui

LIMIT = 2000


def probe(address, optimized):
    if address[0] != "127.0.0.1":
        raise ValueError("loopback only")
    with socket.socket() as peer:
        if optimized and sys.platform == "win32":
            # mstcpip.h: SIO_TCP_INITIAL_RTO, default RTT, no SYN retransmissions.
            # Only change the disposable probe. A timeout never proves refusal.
            import ctypes
            import struct

            winsock = ctypes.WinDLL("ws2_32")
            size = ctypes.c_ulong()
            params = struct.pack("=HBx", 0, 254)
            if winsock.WSAIoctl(ctypes.c_size_t(peer.fileno()), 0x98000011, params,
                                len(params), None, 0, ctypes.byref(size), None, None):
                raise OSError(winsock.WSAGetLastError(), "probe setup failed")
        peer.settimeout(2)
        return peer.connect_ex(address)


def drill(snapshot, optimized=True):
    expected = core.load_snapshot(snapshot)
    web = gui.server(snapshot, 0)
    thread = Thread(target=web.serve_forever, kwargs={"poll_interval": 0.02})
    thread.start()
    try:
        if probe(web.server_address, optimized) != 0:
            raise ValueError("failed positive control")
        connection = http.client.HTTPConnection(*web.server_address, timeout=4)
        try:
            connection.request("GET", "/snapshot")
            response = connection.getresponse()
            if response.status != 200 or json.load(response)["digest"] != expected["digest"]:
                raise ValueError("wrong live snapshot")
        finally:
            connection.close()
    finally:
        start = time.monotonic_ns()
        web.shutdown()
        web.server_close()
        thread.join(timeout=2)
    closed = time.monotonic_ns()
    result = probe(web.server_address, optimized)
    elapsed = (time.monotonic_ns() - start + 999999) // 1000000
    stopped = not thread.is_alive() and web.fileno() == -1 and result == errno.ECONNREFUSED
    return dict(optimized=optimized, close_ns=closed-start, connect_ex=result, limit_ms=LIMIT,
                elapsed_ms=elapsed, stopped=stopped, passed=stopped and elapsed <= LIMIT)


if __name__ == "__main__":
    source = Path(sys.argv[1])
    control = drill(source, False)
    trials = [drill(source) for _ in range(10)]
    print(json.dumps(dict(platform=sys.platform, control=control, trials=trials)))
    sys.exit(0 if all(r["passed"] for r in trials) else 1)
