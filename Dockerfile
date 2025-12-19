FROM ghcr.io/astral-sh/uv:python3.11-bookworm-slim

WORKDIR /app

# Improve performance
ENV UV_COMPILE_BYTECODE=1
ENV UV_LINK_MODE=copy

# Install dependencies (cached)
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --frozen --no-install-project --no-dev

# Copy application code
COPY . .

# Install project itself
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev

# Activate venv
ENV PATH="/app/.venv/bin:$PATH"

# Do not auto-run uv
ENTRYPOINT []

# Run your email worker
CMD ["python", "main.py"]
