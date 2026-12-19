# syntax=docker/dockerfile:1
# Amazing Pizza — Django 5.2 + PostgreSQL + OpenCV (easyocr ย้ายไป ocr microservice)
# Python 3.11 slim + gunicorn ; ตั้งค่าผ่าน .env ; ไม่ใส่ .env ใน image
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    DJANGO_SETTINGS_MODULE=config.settings \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    EASYOCR_MODULE_PATH=/app/.easyocr \
    TORCH_HOME=/app/.torch

WORKDIR /app

# ระบบต้องใช้: build tools + libpq (psycopg2) + Pillow/JPEG + OpenCV runtime (libgl/libglib) + OpenMP (easyocr/PyTorch) + curl
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        libjpeg62-turbo-dev \
        zlib1g-dev \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# ไมโครเซอวิส: web ไม่ต้องมี easyocr (OCR อยู่ที่ ocr service) → image เล็กลง
COPY requirements-web.txt ./
RUN pip install --no-cache-dir -r requirements-web.txt

# non-root
RUN useradd --create-home appuser

COPY --chown=appuser:appuser . .

# โฟลเดอร์ที่เขียนได้ (volume ตอน runtime)
RUN mkdir -p /app/media /app/staticfiles /app/image_staging /app/logs /app/.easyocr /app/.torch \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

ENTRYPOINT ["sh", "/app/docker/entrypoint.sh"]
CMD ["sh", "-c", "exec gunicorn config.wsgi:application --bind 0.0.0.0:8000 --workers ${GUNICORN_WORKERS:-3} --timeout ${GUNICORN_TIMEOUT:-180} --max-requests 1000 --max-requests-jitter 100 --access-logfile - --error-logfile -"]
