FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_CACHE_DIR=/tmp/uv-cache PYTHONUNBUFFERED=1
WORKDIR /repo/workbench
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project && chmod -R a+rX /opt/venv && rm -rf /tmp/uv-cache
EXPOSE 8000
CMD ["sh", "-c", "/opt/venv/bin/python manage.py migrate -v 0 && /opt/venv/bin/python manage.py load_data && /opt/venv/bin/python manage.py runserver 0.0.0.0:8000"]
