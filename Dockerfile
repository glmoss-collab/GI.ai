FROM python:3.12-slim

# poppler-utils gives you pdftotext / pdftoppm — your proven extraction toolchain.
RUN apt-get update \
    && apt-get install -y --no-install-recommends poppler-utils \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY pricebooks/pricebook.schema.json ./pricebooks/pricebook.schema.json
COPY pricebooks/example.pricebook.json ./pricebooks/example.pricebook.json

# Cloud Run injects $PORT. Bind to it.
ENV PORT=8080
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT}
