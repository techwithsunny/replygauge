"""Layered private-request admission coverage."""

from datetime import UTC, datetime
from uuid import UUID

import pytest
from resolvelab_api.evaluation import InMemorySampleAdmissionStore
from resolvelab_api.request_admission import (
    PrivateRequestAdmissionService,
    PrivateRequestLimitExceeded,
)

WORKSPACE = UUID("10000000-0000-4000-8000-000000000001")


def _service(
    store: InMemorySampleAdmissionStore,
    *,
    ip_limit: int = 2,
    workspace_limit: int = 3,
) -> PrivateRequestAdmissionService:
    return PrivateRequestAdmissionService(
        store=store,
        hash_salt="synthetic-private-admission-salt",
        ip_request_limit=ip_limit,
        workspace_request_limit=workspace_limit,
        window_seconds=60,
        clock=lambda: datetime(2026, 8, 18, 12, 0, 5, tzinfo=UTC),
    )


def test_private_limits_hash_identifiers_and_reject_per_ip() -> None:
    store = InMemorySampleAdmissionStore()
    service = _service(store, ip_limit=1)

    service.admit(client_identity="192.0.2.60", workspace_id=WORKSPACE)
    with pytest.raises(PrivateRequestLimitExceeded) as rejected:
        service.admit(client_identity="192.0.2.60", workspace_id=WORKSPACE)

    assert rejected.value.scope == "ip"
    assert rejected.value.retry_after_seconds == 55
    assert all("192.0.2.60" not in key[0] for key in store._buckets)
    assert all(str(WORKSPACE) not in key[0] for key in store._buckets)


def test_workspace_limit_applies_across_distinct_client_addresses() -> None:
    store = InMemorySampleAdmissionStore()
    service = _service(store, ip_limit=5, workspace_limit=1)

    service.admit(client_identity="198.51.100.1", workspace_id=WORKSPACE)
    with pytest.raises(PrivateRequestLimitExceeded) as rejected:
        service.admit(client_identity="198.51.100.2", workspace_id=WORKSPACE)

    assert rejected.value.scope == "workspace"
