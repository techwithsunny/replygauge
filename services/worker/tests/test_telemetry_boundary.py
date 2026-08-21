import pytest
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from resolvelab_worker.retention import OperationalSnapshot
from resolvelab_worker.telemetry import (
    Telemetry,
    safe_attributes,
    telemetry_hash_salt_from_environment,
    workspace_hash,
)


def test_attribute_allowlist_rejects_content_and_unknown_fields() -> None:
    assert safe_attributes({"http.route": "/api/v1/datasets/{dataset_id}"}) == {
        "http.route": "/api/v1/datasets/{dataset_id}"
    }

    with pytest.raises(ValueError, match="not allowlisted"):
        safe_attributes({"ticket.text": "synthetic-canary@example.test"})
    with pytest.raises(ValueError, match="unsafe"):
        safe_attributes({"http.route": "synthetic-canary@example.test"})
    with pytest.raises(ValueError, match="not finite"):
        safe_attributes({"model.cost.usd": float("nan")})


def test_workspace_hash_is_stable_salted_and_opaque() -> None:
    first = workspace_hash("workspace-123", "salt-a")

    assert first == workspace_hash("workspace-123", "salt-a")
    assert first != workspace_hash("workspace-123", "salt-b")
    assert "workspace" not in first
    assert len(first) == 24


def test_non_local_worker_requires_a_telemetry_hash_salt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("RESOLVELAB_TELEMETRY_HASH_SALT", raising=False)

    with pytest.raises(ValueError, match="TELEMETRY_HASH_SALT"):
        telemetry_hash_salt_from_environment("production")

    monkeypatch.setenv("RESOLVELAB_TELEMETRY_HASH_SALT", "production-test-salt")
    assert telemetry_hash_salt_from_environment("production") == "production-test-salt"


def test_error_span_exports_only_safe_exception_class() -> None:
    exporter = InMemorySpanExporter()
    telemetry = Telemetry.create(service_name="resolvelab-test", environment="test")
    telemetry.tracer_provider.add_span_processor(SimpleSpanProcessor(exporter))

    with pytest.raises(RuntimeError):
        with telemetry.measured_span(
            "storage.read",
            {"storage.operation.name": "read"},
            kind="storage",
        ):
            raise RuntimeError("synthetic-canary@example.test")

    spans = exporter.get_finished_spans()
    assert len(spans) == 1
    assert spans[0].attributes["error.type"] == "RuntimeError"
    assert spans[0].events == ()
    assert "synthetic-canary@example.test" not in repr(spans)
    telemetry.shutdown()


def test_operational_metrics_accept_only_non_negative_aggregate_counts() -> None:
    telemetry = Telemetry.create(service_name="resolvelab-test", environment="test")
    telemetry.record_operational_snapshot(
        OperationalSnapshot(
            overdue_raw_objects=0,
            deletion_failures=1,
            pending_dead_letters=2,
            active_runs=3,
            cost_mismatches=0,
        )
    )

    with pytest.raises(ValueError, match="non-negative integers"):
        telemetry.record_operational_snapshot(
            OperationalSnapshot(
                overdue_raw_objects=-1,
                deletion_failures=0,
                pending_dead_letters=0,
                active_runs=0,
                cost_mismatches=0,
            )
        )
    telemetry.shutdown()


def test_product_events_are_closed_aggregate_metrics() -> None:
    reader = InMemoryMetricReader()
    telemetry = Telemetry.create(
        service_name="resolvelab-test",
        environment="test",
        metric_reader=reader,
    )

    telemetry.record_product_event("sample_started")
    telemetry.record_product_event("usefulness_rated", "partly")

    metrics = reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics
    product_metric = next(
        metric for metric in metrics if metric.name == "resolvelab.product.event.count"
    )
    attributes = [dict(point.attributes) for point in product_metric.data.data_points]
    assert {item["resolvelab.product.event.name"] for item in attributes} == {
        "sample_started",
        "usefulness_rated",
    }
    assert all(
        not {"filename", "ticket.text", "user_id", "workspace_id"} & set(item)
        for item in attributes
    )

    with pytest.raises(ValueError, match="not allowlisted"):
        telemetry.record_product_event("ticket_opened")
    with pytest.raises(ValueError, match="Only usefulness"):
        telemetry.record_product_event("sample_completed", "yes")
    with pytest.raises(ValueError, match="requires"):
        telemetry.record_product_event("usefulness_rated", "maybe")
    telemetry.shutdown()
