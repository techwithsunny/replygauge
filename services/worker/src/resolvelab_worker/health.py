"""Worker liveness payload shared by the process and tests."""

from typing import Literal, TypedDict


class WorkerHealth(TypedDict):
    dependencies: list[object]
    service: Literal["worker"]
    status: Literal["ok"]
    version: str


def health_payload() -> WorkerHealth:
    return {
        "dependencies": [],
        "service": "worker",
        "status": "ok",
        "version": "0.1.0",
    }
