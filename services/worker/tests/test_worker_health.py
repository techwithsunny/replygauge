from resolvelab_worker.health import health_payload


def test_worker_health_is_static_and_contains_no_runtime_data() -> None:
    assert health_payload() == {
        "dependencies": [],
        "service": "worker",
        "status": "ok",
        "version": "0.1.0",
    }
