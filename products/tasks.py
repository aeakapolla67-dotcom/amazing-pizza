"""Background tasks.

- run_in_background: fire-and-forget via bounded ThreadPoolExecutor (notification; ไม่บล็อก request)
- verify_payment_task: RQ task สำหรับ async slip verification (worker.py รัน; Django setup แล้ว)
"""
import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="pizza-notify")


def run_in_background(fn, *args, **kwargs):
    """Submit ``fn`` to the worker pool; swallow and log its exceptions."""

    def job():
        close_old_connections()
        try:
            fn(*args, **kwargs)
        except Exception:
            logger.exception("Background task %s failed", getattr(fn, "__name__", fn))
        finally:
            close_old_connections()

    return _executor.submit(job)


def verify_payment_task(order_id, image_path: str) -> str:
    """RQ: รัน slip verification ใน worker + แจ้งแอดมิน (customer notify ใน ocr เอง).

    ใช้ auto_verify_payment sync core ที่มีอยู่ — DB เดียวกันกับ web.
    """
    from .models import Order
    from .ocr import auto_verify_payment

    order = Order.objects.get(pk=order_id)
    result = auto_verify_payment(order, image_path)

    # แจ้งแอดมินเหมือนเส้นทาง sync (ไม่มี request → ส่ง None); best-effort
    try:
        from .notify import notify_admin_new_order, notify_admin_payment

        if result == "verified":
            notify_admin_new_order(order, None)
        else:
            notify_admin_payment(order, None)
    except Exception as e:  # noqa: BLE001
        logger.exception("admin notify in worker failed: %s", e)

    return result
