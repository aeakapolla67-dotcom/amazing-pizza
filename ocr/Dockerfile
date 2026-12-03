# syntax=docker/dockerfile:1
# Amazing Pizza — OCR microservice (easyocr + OpenCV)
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    EASYOCR_MODULE_PATH=/app/.easyocr \
    TORCH_HOME=/app/.torch

WORKDIR /app

# OpenCV runtime + OpenMP สำหรับ PyTorch/easyocr
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 \
        libglib2.0-0 \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN useradd --create-home appuser
COPY --chown=appuser:appuser . .

# โฟลเดอร์แคชโมเดล (mount volume ตอน runtime)
RUN mkdir -p /app/.easyocr /app/.torch && chown -R appuser:appuser /app

USER appuser

EXPOSE 8001

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8001"]
