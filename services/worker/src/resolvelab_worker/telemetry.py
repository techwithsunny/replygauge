"""Privacy-safe OpenTelemetry boundary shared by API and worker processes."""

from __future__ import annotations

import hashlib
import math
import os
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from time import monotonic
from typing import Final, Protocol

from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.metrics import Counter, Histogram, Meter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.trace import Span, Status, StatusCode, Tracer

AttributeValue = str | bool | int | float

ALLOWED_ATTRIBUTES: Final[frozenset[str]] = frozenset(
    {
        "deployment.environment.name",
        "db.operation.name",
        "error.type",
        "http.request.method",
        "http.response.status_code",
        "http.route",
        "model.activity.id",
        "model.attempts",
        "model.cached",
        "model.configuration.id",
        "model.cost.usd",
        "model.input.tokens",
        "model.operation.name",
        "model.output.tokens",
        "resolvelab.result.class",
        "resolvelab.product.event.name",
        "resolvelab.product.event.rating",
        "resolvelab.run.id",
        "resolvelab.workspace.hash",
        "service.name",
        "service.version",
        "storage.operation.name",
        "temporal.activity.attempt",
        "temporal.activity.name",
        "temporal.workflow.id",
    }
)
_SAFE_NAME = re.compile(r"^[a-zA-Z0-9_.:/{}-]{1,160}$")
PRODUCT_EVENT_NAMES: Final[frozenset[str]] = frozenset(
    {
        "sample_started",
        "sample_completed",
        "upload_flow_started",
        "upload_flow_completed",
        "run_completed",
        "run_failed",
        "brief_exported",
        "n8n_exported",
        "delete_requested",
        "delete_completed",
        "usefulness_rated",
    }
)
USEFULNESS_RATINGS: Final[frozenset[str]] = frozenset({"yes", "partly", "not_yet"})


class OperationalMetrics(Protocol):
    """Aggregate-only state accepted by the operations metrics boundary."""

    @property
    def overdue_raw_objects(self) -> int: ...

    @property
    def deletion_failures(self) -> int: ...

    @property
    def pending_dead_letters(self) -> int: ...

    @property
    def active_runs(self) -> int: ...

    @property
    def cost_mismatches(self) -> int: ...


class WritableGauge(Protocol):
    """Small public surface used from OpenTelemetry's synchronous gauge."""

    def set(self, amount: int) -> None: ...


def workspace_hash(workspace_id: str, salt: str) -> str:
    """Return a one-way, environment-scoped workspace correlation value."""

    return hashlib.sha256(f"{salt}\x1f{workspace_id}".encode()).hexdigest()[:24]


def telemetry_hash_salt_from_environment(environment: str) -> str:
    """Load the correlation salt and fail closed in non-local environments."""

    value = os.getenv("RESOLVELAB_TELEMETRY_HASH_SALT")
    if environment in {"staging", "production"} and not value:
        raise ValueError("RESOLVELAB_TELEMETRY_HASH_SALT is required outside local development")
    return value or "resolvelab-local-telemetry-salt"


def safe_attributes(values: Mapping[str, AttributeValue | None]) -> dict[str, AttributeValue]:
    """Validate the complete telemetry attribute surface before span creation."""

    unexpected = set(values) - ALLOWED_ATTRIBUTES
    if unexpected:
        raise ValueError(f"Telemetry attribute is not allowlisted: {sorted(unexpected)[0]}")
    cleaned: dict[str, AttributeValue] = {}
    for key, value in values.items():
        if value is None:
            continue
        if isinstance(value, str):
            if not _SAFE_NAME.fullmatch(value):
                raise ValueError(f"Telemetry attribute value is unsafe: {key}")
        elif not isinstance(value, (bool, int, float)):
            raise TypeError(f"Telemetry attribute value has unsupported type: {key}")
        elif isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"Telemetry attribute value is not finite: {key}")
        cleaned[key] = value
    return cleaned


@dataclass(slots=True)
class Telemetry:
    """Narrow tracing/metrics facade that cannot accept arbitrary attributes."""

    tracer: Tracer
    meter: Meter
    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    _request_count: Counter
    _request_duration: Histogram
    _model_count: Counter
    _model_duration: Histogram
    _activity_count: Counter
    _activity_duration: Histogram
    _storage_count: Counter
    _storage_duration: Histogram
    _database_count: Counter
    _database_duration: Histogram
    _product_event_count: Counter
    _overdue_raw_objects: WritableGauge
    _deletion_failures: WritableGauge
    _pending_dead_letters: WritableGauge
    _active_runs: WritableGauge
    _cost_mismatches: WritableGauge

    @classmethod
    def create(
        cls,
        *,
        service_name: str,
        environment: str,
        endpoint: str | None = None,
        version: str = "0.1.0",
        span_exporter: object | None = None,
        metric_reader: object | None = None,
    ) -> Telemetry:
        exporter_endpoint = _http_endpoint(endpoint) if endpoint else None
        resource = Resource.create(
            safe_attributes(
                {
                    "service.name": service_name,
                    "service.version": version,
                    "deployment.environment.name": environment,
                }
            )
        )
        tracer_provider = TracerProvider(resource=resource)
        if span_exporter is not None:
            tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))  # type: ignore[arg-type]
        elif exporter_endpoint:
            tracer_provider.add_span_processor(
                BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{exporter_endpoint}/v1/traces"))
            )

        readers = []
        if metric_reader is not None:
            readers.append(metric_reader)
        elif exporter_endpoint:
            readers.append(
                PeriodicExportingMetricReader(
                    OTLPMetricExporter(endpoint=f"{exporter_endpoint}/v1/metrics")
                )
            )
        meter_provider = MeterProvider(resource=resource, metric_readers=readers)  # type: ignore[arg-type]
        tracer = tracer_provider.get_tracer("resolvelab.telemetry", version)
        meter = meter_provider.get_meter("resolvelab.telemetry", version)
        return cls(
            tracer=tracer,
            meter=meter,
            tracer_provider=tracer_provider,
            meter_provider=meter_provider,
            _request_count=meter.create_counter("http.server.request.count", unit="{request}"),
            _request_duration=meter.create_histogram("http.server.request.duration", unit="ms"),
            _model_count=meter.create_counter("resolvelab.model.call.count", unit="{call}"),
            _model_duration=meter.create_histogram("resolvelab.model.call.duration", unit="ms"),
            _activity_count=meter.create_counter(
                "resolvelab.workflow.activity.count", unit="{activity}"
            ),
            _activity_duration=meter.create_histogram(
                "resolvelab.workflow.activity.duration", unit="ms"
            ),
            _storage_count=meter.create_counter("resolvelab.storage.operation.count", unit="{op}"),
            _storage_duration=meter.create_histogram(
                "resolvelab.storage.operation.duration", unit="ms"
            ),
            _database_count=meter.create_counter(
                "resolvelab.database.operation.count", unit="{op}"
            ),
            _database_duration=meter.create_histogram(
                "resolvelab.database.operation.duration", unit="ms"
            ),
            _product_event_count=meter.create_counter(
                "resolvelab.product.event.count", unit="{event}"
            ),
            _overdue_raw_objects=meter.create_gauge(
                "resolvelab.operations.overdue_raw_objects", unit="{object}"
            ),
            _deletion_failures=meter.create_gauge(
                "resolvelab.operations.deletion_failures", unit="{failure}"
            ),
            _pending_dead_letters=meter.create_gauge(
                "resolvelab.operations.pending_dead_letters", unit="{item}"
            ),
            _active_runs=meter.create_gauge("resolvelab.operations.active_runs", unit="{run}"),
            _cost_mismatches=meter.create_gauge(
                "resolvelab.operations.cost_mismatches", unit="{record}"
            ),
        )

    def record_operational_snapshot(self, snapshot: OperationalMetrics) -> None:
        """Record content-free aggregate operations state without workspace labels."""

        values = (
            (self._overdue_raw_objects, snapshot.overdue_raw_objects),
            (self._deletion_failures, snapshot.deletion_failures),
            (self._pending_dead_letters, snapshot.pending_dead_letters),
            (self._active_runs, snapshot.active_runs),
            (self._cost_mismatches, snapshot.cost_mismatches),
        )
        for gauge, value in values:
            if not isinstance(value, int) or value < 0:
                raise ValueError("Operational metrics must be non-negative integers")
            gauge.set(value)

    def record_product_event(self, event_name: str, rating: str | None = None) -> None:
        """Record one closed, content-free launch event as an aggregate counter."""

        if event_name not in PRODUCT_EVENT_NAMES:
            raise ValueError("Product event name is not allowlisted")
        if event_name == "usefulness_rated":
            if rating not in USEFULNESS_RATINGS:
                raise ValueError("Usefulness event requires an allowlisted rating")
        elif rating is not None:
            raise ValueError("Only usefulness events may include a rating")
        self._product_event_count.add(
            1,
            safe_attributes(
                {
                    "resolvelab.product.event.name": event_name,
                    "resolvelab.product.event.rating": rating,
                }
            ),
        )

    @contextmanager
    def span(self, name: str, attributes: Mapping[str, AttributeValue | None]) -> Iterator[Span]:
        if not _SAFE_NAME.fullmatch(name):
            raise ValueError("Telemetry span name is unsafe")
        approved = safe_attributes(attributes)
        with self.tracer.start_as_current_span(
            name,
            attributes=approved,
            record_exception=False,
            set_status_on_exception=False,
        ) as current:
            try:
                yield current
            except Exception as error:
                # Never record the exception message or stack: provider and storage
                # errors can contain private response details or object keys.
                error_type = type(error).__name__
                if not _SAFE_NAME.fullmatch(error_type):
                    error_type = "UnknownError"
                current.set_attributes(safe_attributes({"error.type": error_type}))
                current.set_status(Status(StatusCode.ERROR))
                raise

    @contextmanager
    def measured_span(
        self,
        name: str,
        attributes: Mapping[str, AttributeValue | None],
        *,
        kind: str,
    ) -> Iterator[Span]:
        approved = safe_attributes(attributes)
        started = monotonic()
        result_class = "success"
        try:
            with self.span(name, approved) as current:
                yield current
        except Exception:
            result_class = "error"
            raise
        finally:
            metric_attributes = {
                key: value
                for key, value in approved.items()
                if key
                in {
                    "http.request.method",
                    "http.route",
                    "db.operation.name",
                    "model.operation.name",
                    "model.configuration.id",
                    "storage.operation.name",
                    "temporal.activity.name",
                }
            }
            metric_attributes["resolvelab.result.class"] = result_class
            elapsed_ms = (monotonic() - started) * 1000
            counter, duration = {
                "http": (self._request_count, self._request_duration),
                "model": (self._model_count, self._model_duration),
                "activity": (self._activity_count, self._activity_duration),
                "storage": (self._storage_count, self._storage_duration),
                "database": (self._database_count, self._database_duration),
            }[kind]
            counter.add(1, metric_attributes)
            duration.record(elapsed_ms, metric_attributes)

    def shutdown(self) -> None:
        self.meter_provider.shutdown()
        self.tracer_provider.shutdown()


def inert_telemetry(service_name: str) -> Telemetry:
    """Create a local SDK instance with no network exporter."""

    return Telemetry.create(service_name=service_name, environment="test")


def _http_endpoint(value: str) -> str:
    candidate = value.strip()
    if not candidate:
        raise ValueError("Telemetry endpoint must not be empty")
    if "://" not in candidate:
        candidate = f"http://{candidate}"
    if not candidate.startswith(("http://", "https://")):
        raise ValueError("Telemetry endpoint must use HTTP or HTTPS")
    return candidate.rstrip("/")
