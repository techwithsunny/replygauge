FROM python:3.13.18-slim-bookworm AS base
# Security fixes Debian has published since this base image was built.
RUN apt-get update && apt-get upgrade --yes --no-install-recommends && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:0.12.0 /uv /uvx /bin/
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /workspace

COPY pyproject.toml uv.lock ./
COPY packages/contracts/python/pyproject.toml packages/contracts/python/pyproject.toml
COPY services/api/pyproject.toml services/api/pyproject.toml
COPY services/worker/pyproject.toml services/worker/pyproject.toml
COPY packages/contracts/python/src packages/contracts/python/src
COPY services/api/src services/api/src
COPY services/worker/src services/worker/src
RUN uv sync --frozen --no-cache --no-dev --no-editable --package resolvelab-worker \
    && rm -f /bin/uv /bin/uvx \
    && /usr/local/bin/python -m pip uninstall --yes --root-user-action=ignore pip

RUN groupadd --system --gid 1001 resolvelab \
    && useradd --system --uid 1001 --gid resolvelab resolvelab
USER resolvelab
ENV RESOLVELAB_WORKER_HEALTH_HOST=0.0.0.0
EXPOSE 8010
CMD ["/workspace/.venv/bin/python", "-m", "resolvelab_worker"]
