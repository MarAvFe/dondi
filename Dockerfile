# One image for the web app and the worker (ADR-005: one service, SQLite in the data folder).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_PROJECT_ENVIRONMENT=/venv UV_COMPILE_BYTECODE=1 \
    PATH=/venv/bin:$PATH DATA_DIR=/data
RUN pip install --no-cache-dir uv==0.13.* && useradd --uid 10001 --create-home app && mkdir /data && chown app /data
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
# collectstatic only imports settings; the debug flag avoids a fake key in the image. Run time reads .env.
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput
USER app
EXPOSE 8000
# Migrations run on start: the app is the only writer of its own SQLite file (OPS-01).
CMD ["sh", "-c", "python manage.py migrate --noinput && exec gunicorn config.wsgi --bind 0.0.0.0:8000 --workers 2 --threads 4 --access-logfile -"]
