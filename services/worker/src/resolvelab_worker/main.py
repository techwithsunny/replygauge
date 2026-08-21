"""Temporal worker process with a privacy-safe liveness endpoint."""

import json
import os
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import FrameType

from .activity_records import PostgresActivityRecordRepository
from .health import health_payload
from .retention import run_retention_loop
from .telemetry import Telemetry, telemetry_hash_salt_from_environment
from .temporal_activity import IdempotentStageExecutor, IdentifierStageExecutor
from .temporal_worker import run_worker_thread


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
    """Serve liveness while Temporal and retention workers run in background threads."""

    environment = os.getenv("RESOLVELAB_ENVIRONMENT", "development")
    telemetry_hash_salt_from_environment(environment)
    telemetry = Telemetry.create(
        service_name="resolvelab-worker",
        environment=environment,
        endpoint=os.getenv("RESOLVELAB_OTEL_EXPORTER_OTLP_ENDPOINT") or None,
    )
    host = os.getenv("RESOLVELAB_WORKER_HEALTH_HOST", "127.0.0.1")
    port = int(os.getenv("RESOLVELAB_WORKER_HEALTH_PORT", "8010"))
    server = ThreadingHTTPServer((host, port), HealthHandler)
    retention_stop = threading.Event()
    retention_thread = threading.Thread(
        target=run_retention_loop,
        args=(retention_stop, telemetry),
        daemon=True,
        name="retention-sweeper",
    )
    retention_thread.start()
    activity_records = PostgresActivityRecordRepository(
        os.getenv(
            "RESOLVELAB_DATABASE_URL",
            "postgresql://resolvelab:resolvelab-local-only@postgres:5432/resolvelab",
        )
    )
    temporal_thread = threading.Thread(
        target=run_worker_thread,
        args=(
            retention_stop,
            IdempotentStageExecutor(activity_records, IdentifierStageExecutor()),
            telemetry,
        ),
        daemon=True,
        name="temporal-evaluation-worker",
    )
    temporal_thread.start()

    def request_shutdown(_: int, __: FrameType | None) -> None:
        retention_stop.set()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGINT, request_shutdown)
    signal.signal(signal.SIGTERM, request_shutdown)
    server.serve_forever()
    retention_stop.set()
    retention_thread.join(timeout=5)
    temporal_thread.join(timeout=15)
    activity_records.close()
    telemetry.shutdown()


if __name__ == "__main__":
    run()
