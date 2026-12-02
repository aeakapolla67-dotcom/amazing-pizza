import os
import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

logger = logging.getLogger(__name__)


def _get_admin_email():
    try:
        from django.contrib.auth.models import User
        admin = User.objects.filter(is_superuser=True).exclude(email="").first()
        if admin and admin.email:
            return admin.email
    except Exception as e:
        logger.warning("Failed to get admin email from DB: %s", e)
    return os.getenv("ADMIN_EMAIL", "admin@pizzashop.com")


def _fmt_date(d):
    """Format date as dd/mm/yy with Buddhist year."""
    if not d:
        return ""
    return d.strftime(f"{d.day}/{d.month}/{d.year + 543}")


def _build_order_details(order):
    """Build multi-line order detail string for notifications."""
    items = order.items.select_related("product").all()
    queue_date = order.queue_date or order.created_at.date() if order.created_at else timezone.localdate()
    delivery_date = queue_date + timedelta(days=1)

    lines = []

    for item in items:
        name = item.product.name
        qty = item.quantity
        box_str = ""
        if item.with_box and item.box_fee:
            box_str = f" กล่อง{item.quantity}"
        subtotal = item.quantity * item.price + (item.box_fee * item.quantity if item.with_box else 0)
        price_str = f"{int(price)}" if (price := float(item.price)) == int(price) else f"{price:.2f}"
        sub_str = f"{int(subtotal)}" if subtotal == int(subtotal) else f"{subtotal:.2f}"
        lines.append(f"{name}= {qty}{box_str} ={sub_str}")

    item_lines = "\n".join(lines)
    total = float(order.total_price)
    total_str = f"{int(total)}" if total == int(total) else f"{total:.2f}"
    discount = float(order.discount_amount)

    msg_parts = [
        f"👤 {order.customer_name} {order.customer_phone}",
        "",
        item_lines,
        "",
    ]

    if discount > 0:
        discount_str = f"{int(discount)}" if discount == int(discount) else f"{discount:.2f}"
        msg_parts.append(f"ส่วนลด {discount_str}")
        msg_parts.append("")

    msg_parts.append(f"ค่าส่ง ฟรี" if order.customer_address == "รับที่ร้าน" else f"รวมโอน {total_str}")
    msg_parts.append(f"ผลิต {_fmt_date(queue_date)} 👉 ส่ง {_fmt_date(delivery_date)}")

    return "\n".join(msg_parts)


def notify_admin_new_user(user):
    msg = (
        f"🆕 สมาชิกใหม่!\n"
        f"👤 Username: {user.username}\n"
        f"📧 Email: {user.email}\n"
        f"📅 สมัครเมื่อ: {user.date_joined.strftime('%d/%m/%Y %H:%M')}"
    )
    try:
        send_mail(
            subject=f"🆕 สมาชิกใหม่ - {user.username}",
            message=msg,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[_get_admin_email()],
            fail_silently=True,
        )
    except Exception as e:
        logger.warning(f"Admin email failed: {e}")


def notify_admin_new_order(order, request=None):
    from .line_notify import notify_admin_new_order_line
    notify_admin_new_order_line(order)

    details = _build_order_details(order)
    status = "✅ ชำระเงินแล้ว" if order.status == "paid" else "⏳ รอชำระเงิน"
    msg = f"🆕 ออเดอร์ใหม่ #PX{order.id} ({status})\n\n{details}"

    admin_url = os.getenv("ADMIN_URL", "http://localhost:8000/admin-dashboard/orders/")
    try:
        send_mail(
            subject=f"🆕 ออเดอร์ใหม่ #PX{order.id} [{status}] - {order.customer_name}",
            message=f"{msg}\n\nAdmin: {admin_url}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[_get_admin_email()],
            fail_silently=True,
        )
    except Exception as e:
        logger.warning(f"Admin email failed: {e}")


def notify_admin_payment(order, request=None):
    from .line_notify import notify_admin_payment_line
    notify_admin_payment_line(order)

    details = _build_order_details(order)
    msg = f"📤 แจ้งชำระเงิน #PX{order.id}\n\n{details}"

    admin_url = os.getenv("ADMIN_URL", "http://localhost:8000/admin-dashboard/orders/")
    try:
        send_mail(
            subject=f"📤 แจ้งชำระเงิน #PX{order.id} - {order.customer_name}",
            message=f"{msg}\n\nAdmin: {admin_url}",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[_get_admin_email()],
            fail_silently=True,
        )
    except Exception as e:
        logger.warning(f"Admin payment email failed: {e}")


def notify_customer_status_change(order, request=None):
    from .line_notify import notify_status_change_line
    notify_status_change_line(order)

    user = order.user
    if not user:
        return

    profile = getattr(user, "profile", None)
    notify_email = profile.notification_email if profile and profile.notification_email else user.email

    status_labels = dict(order.STATUS)
    label = status_labels.get(order.status, order.status)

    msg = f"📦 อัปเดตสถานะออเดอร์ #PX{order.id}\nสถานะ: {label}\n"
    if order.status == "shipping":
        msg += f"🚚 กำลังจัดส่ง!"
        if order.tracking_number:
            msg += f"\nเลขแทร็ก: {order.tracking_number}"
            if order.carrier:
                msg += f" ({order.carrier_label})"
            tracking_url = order.tracking_url()
            if tracking_url:
                msg += f"\nติดตามพัสดุ: {tracking_url}"
    elif order.status == "completed":
        msg += f"✅ ได้รับสินค้าแล้ว ขอบคุณที่ใช้บริการ! 🍕"
    elif order.status == "paid":
        msg += f"💳 ยืนยันการชำระเงินแล้ว กำลังเตรียมจัดส่ง"

    orders_url = ""
    if request:
        orders_url = request.build_absolute_uri(reverse("my_orders"))
        msg += f"\n\n{orders_url}"

    if profile and profile.email_enabled:
        try:
            send_mail(
                subject=f"📦 อัปเดตสถานะออเดอร์ #PX{order.id}",
                message=msg,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[notify_email],
                fail_silently=True,
            )
        except Exception as e:
            logger.warning("Customer status change email failed: %s", e)
