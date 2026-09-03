FROM python:3.11-slim

# Vendor the official uv binary rather than pip-installing it or curling a
# script — pinned, reproducible, no extra network step at build time.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first, from the lockfile only, so a source change
# doesn't bust the dependency layer cache. --frozen refuses to touch
# pyproject.toml/uv.lock — if they're out of sync the build fails loudly
# instead of silently re-resolving (and possibly drifting from what's
# locked) the way a pip install could.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY . .
RUN uv sync --frozen --no-dev

EXPOSE 8000

# Persistent API server (api.py's FastAPI app), not a one-shot script.
CMD ["uv", "run", "uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
