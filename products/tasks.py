"""RQ tasks (worker รันตัวนี้). Django ต้อง setup ก่อน (ดู worker.py)."""


def verify_payment_task(order_id, image_path: str) -> str:
    """รัน slip verification ใน worker + แจ้งแอดมิน (customer notify ใน ocr เอง).

    ใช้ auto_verify_payment sync core ที่มีอยู่ — DB เดียวกันกับ web.
    """
    import logging

    from .models import Order
    from .ocr import auto_verify_payment

    logger = logging.getLogger(__name__)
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
