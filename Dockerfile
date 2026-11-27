FROM python:3.12-slim

# tzdata: supaya jam di log sesuai WIB
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=Asia/Jakarta

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY run.py .
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh

# App jalan sebagai user biasa. Entrypoint mulai sebagai root hanya untuk
# membereskan izin folder data yang di-mount, lalu turun ke appuser.
RUN useradd --uid 1000 --no-create-home appuser \
    && mkdir -p /app/data && chown appuser:appuser /app/data \
    && sed -i 's/\r$//' /usr/local/bin/docker-entrypoint.sh \
    && chmod +x /usr/local/bin/docker-entrypoint.sh

EXPOSE 8080

HEALTHCHECK --interval=60s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=4)"

ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["python", "run.py"]
