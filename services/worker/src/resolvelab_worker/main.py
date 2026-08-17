"""Idle WP-0.1 worker process with a privacy-safe liveness endpoint."""

import json
import os
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import FrameType

from .health import health_payload


class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/health/live":
            self.send_error(404)
            return

        body = json.dumps(health_payload(), separators=(",", ":")).encode()
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        del format, args


def run() -> None:
    """Serve liveness only; Temporal workflow registration starts in WP-5.1."""

    host = os.getenv("RESOLVELAB_WORKER_HEALTH_HOST", "127.0.0.1")
    port = int(os.getenv("RESOLVELAB_WORKER_HEALTH_PORT", "8010"))
    server = ThreadingHTTPServer((host, port), HealthHandler)

    def request_shutdown(_: int, __: FrameType | None) -> None:
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    server.serve_forever()


if __name__ == "__main__":
    run()
