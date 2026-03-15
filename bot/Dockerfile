FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

WORKDIR /app

# builder
FROM base AS builder

COPY --from=ghcr.io/astral-sh/uv:0.4.15 /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./

RUN uv sync --frozen --no-dev --no-install-project

# runtime
FROM base AS runtime

COPY --from=builder /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH"

COPY bot/app ./app
COPY bot/main.py ./main.py
COPY bot/config.yml ./config.yml

RUN adduser --disabled-password --no-create-home appuser
USER appuser

CMD ["python", "main.py"]
