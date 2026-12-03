"""ส่งงานเข้า Redis queue (RQ) สำหรับ async slip verification (Phase 2).

ใช้เมื่อ ASYNC_OCR=1. ต้องมี redis service + worker (ดู worker.py / docker-compose.yml)
ถ้าไม่ได้ตั้ง REDIS_URL ใช้ redis://localhost:6379
"""
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
QUEUE_NAME = os.getenv("SLIP_QUEUE", "slip")
JOB_TIMEOUT = int(os.getenv("SLIP_JOB_TIMEOUT", "300"))


def _queue():
    from redis import Redis
    from rq import Queue

    return Queue(QUEUE_NAME, connection=Redis.from_url(REDIS_URL))


def enqueue_slip_verification(order, image_path: str):
    """คิว task `products.tasks.verify_payment_task` — คืน job (ไม่รอผล)."""
    return _queue().enqueue(
        "products.tasks.verify_payment_task",
        order.pk,
        image_path,
        job_timeout=JOB_TIMEOUT,
    )
