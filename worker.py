"""RQ worker entry — รัน Django setup แล้วฟัง queue 'slip' (หรือ $SLIP_QUEUE).

ใช้ image เดียวกับ web (มี rq+redis) ; ไม่ต้องมี easyocr ; OCR ผ่าน OCR_SERVICE_URL
"""
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from redis import Redis  # noqa: E402
from rq import Queue, Worker  # noqa: E402

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
QUEUE_NAME = os.getenv("SLIP_QUEUE", "slip")

if __name__ == "__main__":
    conn = Redis.from_url(REDIS_URL)
    worker = Worker([Queue(QUEUE_NAME, connection=conn)], connection=conn)
    worker.work()
