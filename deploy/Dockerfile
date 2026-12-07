FROM ghcr.io/astral-sh/uv:0.11.7 AS uv
FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS build
COPY --from=uv /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
COPY packages/core/ packages/core/
COPY apps/api/ apps/api/
RUN uv sync --frozen --no-dev --no-editable --package experimentlab-api --extra s3 --no-cache

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
ARG EXPERIMENTLAB_GIT_SHA
RUN python -c 'import re,sys; assert re.fullmatch("[0-9a-f]{7,40}",sys.argv[1])' "$EXPERIMENTLAB_GIT_SHA"
ENV EXPERIMENTLAB_ENV=demo SESSION_COOKIE_SECURE=true \
    EXPERIMENTLAB_GIT_SHA=$EXPERIMENTLAB_GIT_SHA EXPERIMENTLAB_LOCK_PATH=/app/uv.lock \
    PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
    EXPERIMENTLAB_WORKER_PER_OWNER_LIMIT=1 EXPERIMENTLAB_WORKER_POLL_SECONDS=5
WORKDIR /app
RUN useradd --uid 10001 --create-home app
COPY --from=build /app/.venv/ /app/.venv/
COPY uv.lock ./
COPY deploy/serve.py deploy/serve.py
USER 10001:10001
EXPOSE 7860
CMD ["python", "deploy/serve.py"]
