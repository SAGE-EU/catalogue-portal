FROM python:3.14.3

COPY --from=ghcr.io/astral-sh/uv:0.13.9 /uv /uvx /bin/

WORKDIR /app

# Don't write pyc files to disk
ENV PYTHONDONTWRITEBYTECODE=1
# Don't buffer stdout and stderr
ENV PYTHONUNBUFFERED=1
# Install dependencies into the image's system Python, use the interpreter from the base image
ENV UV_PROJECT_ENVIRONMENT=/usr/local \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy

COPY pyproject.toml uv.lock /app/

# --inexact keeps the base image's own packages (pip etc.) in place
RUN uv sync --locked --no-dev --inexact --no-cache

COPY alembic alembic
COPY alembic.ini .
COPY app app

CMD ["uvicorn", "--host", "0.0.0.0", "--port", "8000", "app.main:app"]
