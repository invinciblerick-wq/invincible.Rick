FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0 \
    PORT=8765 \
    AUTO_SYNC_US_CSL=1

COPY . /app

RUN mkdir -p /app/reports

EXPOSE 8765

CMD ["sh", "-c", "python3 webapp/server.py --host 0.0.0.0 --port ${PORT:-8765}"]
