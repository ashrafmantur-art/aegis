FROM python:3.11-slim

WORKDIR /app

# Flush stdout/stderr immediately (no Python buffering) so `docker compose
# logs` / `docker compose up` show output in real time instead of
# appearing to hang -- and don't write .pyc files into the bind-mounted
# source tree (see docker-compose.yml's `./backend:/app` volume).
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

# System libraries needed by psycopg2, python-magic, and yara-python
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libmagic1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

# docker-compose.yml defines the actual healthcheck (it needs the app
# already listening, which only makes sense once the container is
# running under compose) -- this one is a fallback for anyone who runs
# the image standalone (`docker run`) outside compose.
HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=10 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
