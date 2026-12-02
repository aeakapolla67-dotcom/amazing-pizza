import logging

import requests
import json
from django.conf import settings

logger = logging.getLogger(__name__)


def send_line_notify(message: str):
    token = settings.LINE_CHANNEL_ACCESS_TOKEN
    admin_id = settings.LINE_ADMIN_USER_ID
    if not token or not admin_id:
        return

    url = "https://api.line.me/v2/bot/message/push"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {token}",
    }
    payload = {
        "to": admin_id,
        "messages": [{"type": "text", "text": message}],
    }
    try:
        requests.post(url, headers=headers, data=json.dumps(payload), timeout=5)
    except Exception as e:
        logger.warning("LINE notify failed: %s", e)


def _build_order_message(order):
    from .notify import _build_order_details
    details = _build_order_details(order)
    return f"🆕 ออเดอร์ใหม่ #PX{order.id}\n\n{details}"


def notify_admin_new_order_line(order):
    from .notify import _build_order_details
    details = _build_order_details(order)
    status = "✅ ชำระเงินแล้ว" if order.status == "paid" else "⏳ รอชำระเงิน"
    msg = f"🆕 ออเดอร์ใหม่ #PX{order.id} ({status})\n\n{details}"
    send_line_notify(msg)


def notify_admin_payment_line(order):
    from .notify import _build_order_details
    details = _build_order_details(order)
    msg = f"📤 แจ้งชำระเงิน #PX{order.id}\n\n{details}"
    send_line_notify(msg)


def notify_status_change_line(order):
    status_labels = dict(order.STATUS)
    label = status_labels.get(order.status, order.status)
    icons = {"pending": "⏳", "paid": "✅", "shipping": "🚚", "completed": "🎉", "cancelled": "❌"}
    icon = icons.get(order.status, "📦")
    msg = (
        f"{icon} #PX{order.id}\n"
        f"สถานะ: {label}\n"
        f"👤 {order.customer_name}"
    )
    if order.status == "shipping" and order.tracking_number:
        msg += f"\nเลขแทร็ก: {order.tracking_number}"
        if order.carrier:
            msg += f" ({order.carrier_label})"
        tracking_url = order.tracking_url()
        if tracking_url:
            msg += f"\nติดตามพัสดุ: {tracking_url}"
    send_line_notify(msg)
