import logging

from django.conf import settings
from django.contrib import admin
from django.utils import timezone
from django.utils.html import format_html
from .models import Product, Cart, CartItem, Order, OrderItem, Category, OrderLog, Review, Coupon, PaymentVerification, SlipEvidence

logger = logging.getLogger(__name__)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "icon", "order"]
    list_editable = ["order"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["name", "category", "price", "is_featured", "is_active"]
    list_editable = ["price", "is_featured", "is_active"]
    list_filter = ["category", "is_featured", "is_active"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


class OrderLogInline(admin.TabularInline):
    model = OrderLog
    extra = 0
    readonly_fields = ["status_from", "status_to", "note", "created_at"]
    can_delete = False
    verbose_name = "ประวัติสถานะ"
    verbose_name_plural = "ประวัติสถานะ"

    def has_add_permission(self, request, obj=None):
        return False


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ["product", "quantity", "price", "subtotal"]


class SlipEvidenceInline(admin.TabularInline):
    model = SlipEvidence
    extra = 0
    readonly_fields = ["file", "file_hash", "bank_code", "reference", "ocr_amount", "ocr_date", "qr_data", "uploaded_at"]
    can_delete = False
    verbose_name = "สลิปที่อัปโหลด"
    verbose_name_plural = "สลิปที่อัปโหลด"

    def has_add_permission(self, request, obj=None):
        return False


class PaymentVerificationInline(admin.StackedInline):
    """แสดงผลตรวจสลิปแบบมีโครงสร้าง (result/reason_code) — ดู
    products/ocr.py ("Final Flow v1") กับ audit trail ตอนแอดมินตัดสินใจเอง
    (resolved_by/admin_decision/admin_note) ไว้ใช้วัดว่า auto-approve แม่น
    แค่ไหนเทียบกับที่แอดมินต้องมาแก้ทีหลัง"""
    model = PaymentVerification
    extra = 0
    readonly_fields = ["result", "reason_code", "created_at", "updated_at"]
    fields = ["result", "reason_code", "resolved_by", "admin_decision", "admin_note", "resolved_at", "created_at", "updated_at"]
    can_delete = False
    verbose_name = "ผลตรวจสลิป"
    verbose_name_plural = "ผลตรวจสลิป"

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = [
        "id", "customer_name", "total_price", "status",
        "payment_status_badge", "slip_badge", "created_at"
    ]
    list_filter = ["status", "created_at"]
    search_fields = ["customer_name", "customer_phone", "id"]
    inlines = [OrderItemInline, PaymentVerificationInline, OrderLogInline]
    readonly_fields = ["created_at", "total_price", "slip_hash", "slip_verified_at", "paid_at"]
    list_editable = ["status"]
    actions = ["mark_paid", "mark_shipping", "mark_completed"]

    def payment_status_badge(self, obj):
        if obj.payment_slip:
            return format_html('<span style="color:green;">✅ แจ้งโอนแล้ว</span>')
        return format_html('<span style="color:orange;">⏳ ยังไม่แจ้ง</span>')
    payment_status_badge.short_description = "การชำระ"

    def slip_badge(self, obj):
        if obj.slip_verified_at:
            return format_html('<span style="color:green;">✅ Auto</span>')
        if obj.payment_slip and obj.status == "pending":
            return format_html('<span style="color:blue;">📄 รอตรวจ</span>')
        return ""
    slip_badge.short_description = "สลิป"

    def save_model(self, request, obj, form, change):
        status_changed = False
        if change:
            old = Order.objects.get(pk=obj.pk)
            if old.status != obj.status:
                status_changed = True
                OrderLog.objects.create(
                    order=obj,
                    status_from=old.status,
                    status_to=obj.status,
                    note=f"Admin ({request.user}): เปลี่ยนจาก {dict(Order.STATUS).get(old.status, old.status)} → {dict(Order.STATUS).get(obj.status, obj.status)}",
                )
        super().save_model(request, obj, form, change)
        if change and status_changed:
            try:
                from .notify import notify_customer_status_change
                notify_customer_status_change(obj, request)
            except Exception as e:
                logger.exception("save_model notify failed: %s", e)

    def mark_paid(self, request, queryset):
        for order in queryset:
            old_status = order.status
            order.status = "paid"
            order.paid_at = timezone.now()
            order.save(update_fields=["status", "paid_at"])
            if old_status != "paid":
                OrderLog.objects.create(
                    order=order, status_from=old_status, status_to="paid",
                    note=f"Admin bulk: {request.user}",
                )
                try:
                    from .notify import notify_customer_status_change
                    notify_customer_status_change(order, request)
                except Exception as e:
                    logger.exception("mark_paid notify failed: %s", e)
        self.message_user(request, f"เปลี่ยนสถานะ {queryset.count()} ออเดอร์เป็น 'ชำระเงินแล้ว'")
    mark_paid.short_description = "✅ ยืนยันการชำเงิน (paid)"

    def mark_shipping(self, request, queryset):
        for order in queryset:
            old_status = order.status
            order.status = "shipping"
            order.save(update_fields=["status"])
            if old_status != "shipping":
                OrderLog.objects.create(
                    order=order, status_from=old_status, status_to="shipping",
                    note=f"Admin bulk: {request.user}",
                )
                try:
                    from .notify import notify_customer_status_change
                    notify_customer_status_change(order, request)
                except Exception as e:
                    logger.exception("mark_shipping notify failed: %s", e)
        self.message_user(request, f"เปลี่ยนสถานะ {queryset.count()} ออเดอร์เป็น 'กำลังจัดส่ง'")
    mark_shipping.short_description = "🚚 กำลังจัดส่ง (shipping)"

    def mark_completed(self, request, queryset):
        for order in queryset:
            old_status = order.status
            order.status = "completed"
            order.save(update_fields=["status"])
            if old_status != "completed":
                OrderLog.objects.create(
                    order=order, status_from=old_status, status_to="completed",
                    note=f"Admin bulk: {request.user}",
                )
                try:
                    from .notify import notify_customer_status_change
                    notify_customer_status_change(order, request)
                except Exception as e:
                    logger.exception("mark_completed notify failed: %s", e)
        self.message_user(request, f"เปลี่ยนสถานะ {queryset.count()} ออเดอร์เป็น 'สำเร็จ'")
    mark_completed.short_description = "✅ สำเร็จ (completed)"


@admin.register(PaymentVerification)
class PaymentVerificationAdmin(admin.ModelAdmin):
    """หน้าดูภาพรวมผลตรวจสลิปทั้งหมด — ใช้เช็คว่า auto-approve แม่นแค่ไหน
    เทียบกับที่แอดมินต้องมาแก้ทีหลัง (ดู admin_decision) และดูว่ามีเคส
    REVIEW/ต้องเช็คเองค้างอยู่กี่รายการ"""
    list_display = ["order", "result", "reason_code", "admin_decision", "resolved_by", "created_at"]
    list_filter = ["result", "reason_code", "admin_decision"]
    search_fields = ["order__id", "order__customer_name", "order__customer_phone"]
    readonly_fields = ["order", "result", "reason_code", "created_at", "updated_at"]
    inlines = [SlipEvidenceInline]


admin.site.register(Cart)
admin.site.register(CartItem)
admin.site.register(OrderLog)
admin.site.register(Review)
admin.site.register(Coupon)

admin.site.site_header = f"{settings.SHOP_NAME} Admin 🍕"
admin.site.site_title = f"{settings.SHOP_NAME} Admin"
admin.site.index_title = "แดชบอร์ด"
