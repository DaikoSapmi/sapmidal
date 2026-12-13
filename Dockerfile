FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    OUTPUT_DIR=/srv/www \
    REFRESH_INTERVAL=1800 \
    TZ=Europe/Oslo

WORKDIR /app
COPY build.py entrypoint.sh /app/
RUN chmod +x /app/entrypoint.sh && mkdir -p /srv/www

EXPOSE 8000
ENTRYPOINT ["/app/entrypoint.sh"]
