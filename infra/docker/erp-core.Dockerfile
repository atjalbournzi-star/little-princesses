FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py db_client.py pg_service.py ./
COPY erp_core ./erp_core
COPY routes ./routes
COPY domains ./domains
COPY services/pg ./services/pg
COPY services/security ./services/security
COPY migrations ./migrations
COPY scripts/run_migrations.py ./scripts/run_migrations.py

ENV FLASK_HOST=0.0.0.0
ENV PORT=5000

EXPOSE 5000

HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5000/api/v1/health', timeout=3)" || exit 1

CMD ["python", "app.py"]
