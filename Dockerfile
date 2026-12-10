FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN apt-get update && apt-get install -y --no-install-recommends postgresql-client && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home tenderguru && mkdir /data && chown tenderguru /data
COPY apps ./apps
COPY services ./services
COPY data ./data
USER tenderguru
ENV TENDERGURU_DB=/data/tenderguru.sqlite3
EXPOSE 8000
CMD ["uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
