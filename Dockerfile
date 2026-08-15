FROM python:3.11-slim

WORKDIR /app

# System deps for optional heavy packages
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt || pip install --no-cache-dir \
    fastapi==0.104.0 "uvicorn[standard]==0.24.0" sqlalchemy==2.0.23 \
    redis==5.0.1 httpx python-dotenv pandas pytest python-multipart twilio \
    python-telegram-bot==20.7

COPY . .

# Persist DB and demo cache
ENV DATABASE_URL=sqlite:////data/omnicore.db
ENV REDIS_URL=redis://redis:6379/0
RUN mkdir -p /data

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
