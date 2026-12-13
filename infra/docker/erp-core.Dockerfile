FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py db_client.py pg_service.py schema_postgresql.sql ./
COPY erp_core ./erp_core
COPY routes ./routes
COPY domains ./domains
COPY services/pg ./services/pg
COPY services/security ./services/security
COPY services/observability ./services/observability
COPY services/sync ./services/sync
COPY migrations ./migrations
COPY sql ./sql
COPY scripts/run_migrations.py scripts/run_sync_worker.py ./scripts/

RUN mkdir -p /app/.keys /app/storage

ENV FLASK_HOST=0.0.0.0
ENV PORT=5000
ENV LOCAL_MEDIA_DIR=/app/storage

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/v1/health', timeout=3)" || exit 1

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "--threads", "4", "--timeout", "90", "--access-logfile", "-", "--error-logfile", "-", "app:app"]
