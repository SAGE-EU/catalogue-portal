FROM python:3.14.3

# Install uv from the official image
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /bin/

WORKDIR /app

# Avoid creating .pyc files and ensure logs are written directly to stdout/stderr.
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Configure uv:
# - copy packages instead of using hard links (required for Docker image layers),
# - use the Python interpreter provided by the base image,
# - precompile Python files to improve application startup time.
ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_COMPILE_BYTECODE=1

# Copy dependency manifests first to take advantage of Docker layer caching.
COPY pyproject.toml uv.lock /app/

# Install locked production dependencies into /app/.venv without installing the project itself.
RUN uv sync --locked --no-dev --no-install-project

# Make the virtual environment available without explicitly calling uv run.
ENV PATH="/app/.venv/bin:$PATH"

# Copy application source code and database migration configuration.
COPY alembic alembic
COPY alembic.ini .
COPY app app

CMD ["uvicorn", "--host", "0.0.0.0", "--port", "8000", "app.main:app"]