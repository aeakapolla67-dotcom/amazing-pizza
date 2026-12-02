import uuid
import os
from io import BytesIO
from django.db import models
from django.conf import settings
from django.utils.text import slugify
from django.core.files.base import ContentFile
from PIL import Image as PILImage


class Category(models.Model):
    name = models.CharField(max_length=100)
    icon = models.CharField(max_length=10, default="🍕", help_text="emoji icon")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Categories"
        ordering = ["order"]

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="products"
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True, blank=True)
    size = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text="ขนาดแป้งเป็นนิ้ว เช่น 10"
    )
    description = models.TextField(blank=True)

    image = models.ImageField(
        upload_to="products/",
        blank=True,
        null=True
    )
    thumbnail = models.ImageField(
        upload_to="products/thumbs/",
        blank=True,
        null=True
    )

    price = models.DecimalField(max_digits=10, decimal_places=2)
    box_price = models.DecimalField(
        max_digits=8, decimal_places=2, default=5,
        help_text="ค่ากล่องต่อชิ้น (0 = ราคานี้รวมกล่องแล้ว)",
    )
    min_order_qty = models.PositiveIntegerField(
        default=1, help_text="จำนวนขั้นต่ำต่อการสั่ง (เช่น มินิ 3 นิ้ว = 100 แผ่น)",
    )

    is_active = models.BooleanField(default=True)
    is_featured = models.BooleanField(default=False, verbose_name="โปรโมชั่น")
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)

    def make_thumbnail(self):
        if not self.image:
            return
        img = PILImage.open(self.image)
        if img.mode in ("RGBA", "LA", "P"):
            img = img.convert("RGB")
        thumb_size = (400, 400)
        img.thumbnail(thumb_size, PILImage.LANCZOS)
        thumb_io = BytesIO()
        img.save(thumb_io, format="JPEG", quality=85)
        name = os.path.splitext(self.image.name)[0] + "_thumb.jpg"
        return ContentFile(thumb_io.getvalue()), name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=True)
            self.slug = base
            suffix = 1
            while Product.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                self.slug = f"{base}-{suffix}"
                suffix += 1

        is_new = self.pk is None
        old_image_name = None
        if not is_new:
            try:
                old = Product.objects.get(pk=self.pk)
                old_image_name = old.image.name
            except Product.DoesNotExist:
                pass

        # ลบรูป → ต้องลบ thumbnail ด้วย (ไม่งั้นรูปเก่าค้างโชว์ในหน้าร้าน)
        if not self.image and old_image_name and self.thumbnail:
            self.thumbnail.delete(save=False)
            self.thumbnail = None
        image_changed = is_new or bool(self.image and self.image.name != old_image_name)

        super().save(*args, **kwargs)

        # เปลี่ยนรูป → สร้าง thumbnail ใหม่เสมอ (เดิมเช็กแต่ thumbnail เลยใช้รูปเก่าค้าง)
        if self.image and (image_changed or not self.thumbnail):
            try:
                thumb = self.make_thumbnail()
                if thumb:
                    thumb_file, thumb_name = thumb
                    if self.thumbnail and self.thumbnail.name != thumb_name:
                        self.thumbnail.delete(save=False)
                    self.thumbnail.save(thumb_name, thumb_file, save=False)
                    super().save(update_fields=["thumbnail"])
            except Exception:
                pass

    def get_absolute_url(self):
        from django.urls import reverse
        # ใช้ slug เป็นคีย์เสมอ เพราะ `size` ไม่ unique
        # (เช่น มินิ 3 นิ้ว และ เซ็ตมินิ มี size=3 ทั้งคู่)
        return reverse("product_detail_slug_redirect", args=[self.slug])

    def __str__(self):
        return self.name


class Cart(models.Model):
    session_id = models.CharField(
        max_length=100,
        unique=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.session_id


class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )

    quantity = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True, blank=True, null=True)
    with_box = models.BooleanField(default=False, verbose_name="รับพร้อมกล่อง")

    class Meta:
        unique_together = ("cart", "product")

    @property
    def box_fee_total(self):
        return self.quantity * self.product.box_price if self.with_box else 0

    @property
    def subtotal(self):
        return self.quantity * self.product.price + self.box_fee_total

    @property
    def unit_price_display(self):
        base = self.product.price
        box = self.product.box_price if self.with_box else 0
        return base + box

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(choices=[(i, i) for i in range(1, 6)])
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("user", "product")

    def __str__(self):
        return f"{self.user} ★{self.rating} — {self.product.name}"


class Coupon(models.Model):
    code = models.CharField(max_length=50, unique=True)
    discount_type = models.CharField(
        max_length=10,
        choices=[("percent", "เปอร์เซ็นต์"), ("fixed", "จำนวนเงิน")],
    )
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2)
    min_order = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    usage_limit = models.PositiveIntegerField(default=0, help_text="0 = ไม่จำกัด")
    used_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_valid(self):
        from django.utils import timezone
        now = timezone.now()
        return (
            self.is_active
            and self.valid_from <= now <= self.valid_until
            and (self.usage_limit == 0 or self.used_count < self.usage_limit)
        )

    def calculate_discount(self, total):
        """Single source of truth for discount math — used by both the
        AJAX preview (validate_coupon) and the real checkout so the two
        never disagree on the amount charged."""
        from decimal import Decimal

        if self.discount_type == "percent":
            discount = total * self.discount_amount / Decimal("100")
            cap = self.discount_amount * Decimal("10")
            if discount > cap:
                discount = cap
            return discount
        return self.discount_amount

    def __str__(self):
        return self.code


class Order(models.Model):

    STATUS = [
        ("pending", "รอชำระเงิน"),
        ("paid", "ชำระเงินแล้ว"),
        ("shipping", "กำลังจัดส่ง"),
        ("completed", "สำเร็จ"),
        ("cancelled", "ยกเลิก"),
    ]

    PAYMENT_METHODS = [
        ("promptpay", "โอนผ่านพร้อมเพย์"),
        ("cod", "เก็บปลายทาง"),
        ("pickup", "รับที่ร้าน"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="orders",
        null=True,
        blank=True,
    )
    customer_name = models.CharField(max_length=100)
    customer_phone = models.CharField(max_length=20)
    customer_address = models.TextField()

    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS,
        default="pending"
    )

    payment_method = models.CharField(
        max_length=20,
        choices=PAYMENT_METHODS,
        default="promptpay",
    )
    pickup_time = models.TimeField(null=True, blank=True, help_text="เวลามารับสินค้า (ต้องหลัง 15:00 น.)")
    queue_date = models.DateField(null=True, blank=True, verbose_name="คิวผลิต")
    coupon_code = models.CharField(max_length=50, blank=True, default="")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    shipping_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    payment_slip = models.ImageField(
        upload_to="slips/",
        blank=True,
        null=True,
    )
    slip_hash = models.CharField(max_length=64, blank=True, default="", help_text="SHA256 ป้องกันใช้สลิปซ้ำ")
    slip_verified_at = models.DateTimeField(blank=True, null=True)
    paid_at = models.DateTimeField(blank=True, null=True)
    tracking_number = models.CharField(max_length=100, blank=True, default="", help_text="เลขแทร็กพัสดุ")
    carrier = models.CharField(max_length=20, blank=True, default="", help_text="บริษัทขนส่ง")
    request_token = models.CharField(
        max_length=64,
        blank=True,
        default="",
        db_index=True,
        help_text="_idempotency key จากหน้า checkout กันกดซ้ำ/จ่ายซ้ำ",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # DB-level backstop against slip reuse. The application already
            # checks "has this exact file hash been used before?" prior to
            # saving, but that check-then-save isn't atomic — two uploads of
            # the identical slip file landing at the same instant could both
            # pass the check before either has saved. A plain unique=True on
            # slip_hash won't work here since most orders never upload a
            # slip and share the blank default "" — this constraint only
            # applies once slip_hash is actually set.
            models.UniqueConstraint(
                fields=["slip_hash"],
                condition=~models.Q(slip_hash=""),
                name="unique_nonempty_order_slip_hash",
            ),
            # A retried checkout (double-click / browser resend after a slow
            # response) reuses the same request_token. The conditional unique
            # constraint lets concurrent requests race safely: only one Order
            # can ever be created per token, even without an app-level check.
            models.UniqueConstraint(
                fields=["user", "request_token"],
                condition=~models.Q(request_token=""),
                name="unique_nonempty_order_request_token",
            ),
        ]

    CARRIER_URLS = {
        "thailandpost": "https://track.thailandpost.co.th/?trackNumber={}",
        "kerry": "https://th.kerryexpress.com/tracking/?track={}",
        "flash": "https://www.flashexpress.co.th/tracking/{}",
        "jt": "https://www.jtexpress.co.th/tracking/{}",
        "dhl": "https://www.dhl.com/th-th/home/tracking.html?tracking-id={}",
        "ninjavan": "https://www.ninjavan.co/th/tracking?awb={}",
        "best": "https://www.best-inc.co.th/track?barcode={}",
    }

    CARRIER_LABELS = {
        "thailandpost": "ไปรษณีย์ไทย",
        "kerry": "Kerry Express",
        "flash": "Flash Express",
        "jt": "J&T Express",
        "dhl": "DHL",
        "ninjavan": "Ninja Van",
        "best": "BEST Express",
    }

    @property
    def tracking_url(self):
        if self.tracking_number and self.carrier in self.CARRIER_URLS:
            return self.CARRIER_URLS[self.carrier].format(self.tracking_number)
        return ""

    @property
    def carrier_label(self):
        return self.CARRIER_LABELS.get(self.carrier, self.carrier)

    @staticmethod
    def calculate_queue_date(order_time=None):
        from django.utils import timezone
        now = order_time or timezone.localtime(timezone.now())
        cutoff = now.replace(hour=9, minute=0, second=0, microsecond=0)
        if now.time() < cutoff.time():
            return now.date()
        else:
            return now.date() + timezone.timedelta(days=1)

    def __str__(self):
        return f"Order #{self.id}"


class OrderLog(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="logs")
    status_from = models.CharField(max_length=20, blank=True, default="")
    status_to = models.CharField(max_length=20)
    note = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "Order logs"

    def __str__(self):
        return f"#{self.order.id}: {self.status_from} → {self.status_to}"


class PaymentVerification(models.Model):
    """
    บันทึกผลตรวจสลิปแบบมีโครงสร้าง (reason_code) แทนที่จะอ่านจาก OrderLog
    ด้วยข้อความล้วนๆ — 1 ออเดอร์มี "เคสตรวจสลิป" ที่ active ได้แค่ 1 อันเสมอ
    (บังคับด้วย OneToOneField ระดับ DB ไม่ต้องเขียน logic เช็คแยก) ดีไซน์ตาม
    เอกสาร "ระบบตรวจสลิปโอนเงิน — Final Flow v1" (19 ก.ย. 2569)
    """

    RESULT_CHOICES = [
        ("APPROVED", "อนุมัติอัตโนมัติ"),
        ("REVIEW", "รอแอดมินตรวจ"),
        ("REJECTED", "ปฏิเสธ"),
    ]

    REASON_CODE_CHOICES = [
        ("ORDER_NOT_PENDING", "ออเดอร์ไม่ได้อยู่ในสถานะรอชำระเงิน"),
        ("INVALID_FILE", "ไฟล์ผิดชนิด/ขนาดเกิน/เปิดไม่ได้"),
        ("DUPLICATE_FILE", "ไฟล์สลิปซ้ำกับที่เคยใช้ (hash เดียวกัน)"),
        ("DUPLICATE_REFERENCE", "เลขอ้างอิงธุรกรรมซ้ำกับที่เคยใช้ (ธนาคารเดียวกัน)"),
        ("QR_NOT_FOUND", "อ่าน QR ในสลิปไม่ได้"),
        ("INVALID_QR", "QR อ่านได้แต่โครงสร้างข้อมูลผิดปกติ"),
        ("VERIFICATION_INCOMPLETE", "ตรวจสอบบางเงื่อนไขไม่ได้ (เช่น timeout)"),
        ("AMOUNT_OVER_CAP", "ยอดเกินเพดานที่อนุมัติอัตโนมัติได้ ต้องให้แอดมินตรวจเสมอ"),
        ("AMOUNT_MISMATCH", "ยอดเงินไม่ตรงกับออเดอร์"),
        ("WRONG_RECIPIENT", "ผู้รับใน QR ไม่ใช่บัญชีร้าน"),
        ("TRANSACTION_REPLAY", "เป็น QR ขอชำระเงินของร้านเอง ไม่ใช่หลักฐานการโอน (replay)"),
        ("STALE_TRANSACTION", "วันที่/เวลาในสลิปเก่าเกินช่วงที่อนุญาต"),
        ("QR_VERIFIED", "QR ยืนยันร้าน+ยอด+เวลาครบทุกเงื่อนไข"),
    ]

    # reason_code ที่เป็นสัญญาณโกงชัดเจน → แจ้งเตือนแอดมินทันที (Security
    # Alert) ส่วนที่เหลือ (ข้อมูลผิดพลาดทั่วไป) แค่แจ้งลูกค้าเฉยๆ พอ กันไม่ให้
    # แอดมินเจอแจ้งเตือนถี่จนเริ่มเมิน (alert fatigue)
    ALERT_REASON_CODES = {
        "DUPLICATE_FILE",
        "DUPLICATE_REFERENCE",
        "WRONG_RECIPIENT",
        "TRANSACTION_REPLAY",
        "STALE_TRANSACTION",
    }

    ADMIN_DECISION_CHOICES = [
        ("APPROVED_MANUALLY", "แอดมินอนุมัติเอง"),
        ("REJECTED_MANUALLY", "แอดมินปฏิเสธเอง"),
    ]

    order = models.OneToOneField(
        Order, on_delete=models.CASCADE, related_name="verification"
    )
    result = models.CharField(max_length=20, choices=RESULT_CHOICES)
    reason_code = models.CharField(max_length=30, choices=REASON_CODE_CHOICES)

    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_payment_verifications",
    )
    admin_decision = models.CharField(
        max_length=20, choices=ADMIN_DECISION_CHOICES, blank=True, default=""
    )
    admin_note = models.TextField(blank=True, default="")
    resolved_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["result", "reason_code"]),
            models.Index(fields=["created_at"]),
        ]

    @property
    def needs_admin_alert(self) -> bool:
        return self.reason_code in self.ALERT_REASON_CODES

    def approve_manually(self, admin, note: str = "") -> None:
        """ทางเดียวที่ควรใช้แก้เป็น 'แอดมินอนุมัติเอง' — เซ็ตทุก field ที่
        เกี่ยวข้องพร้อมกันทีเดียว กันไม่ให้มีที่ไหนแก้ field เดี่ยวๆ แล้วลืม
        เซ็ต resolved_by/resolved_at จนข้อมูล audit trail ไม่ครบ"""
        from django.utils import timezone

        self.admin_decision = "APPROVED_MANUALLY"
        self.resolved_by = admin
        self.admin_note = note
        self.resolved_at = timezone.now()
        self.save(update_fields=["admin_decision", "resolved_by", "admin_note", "resolved_at"])

    def reject_manually(self, admin, note: str = "") -> None:
        from django.utils import timezone

        self.admin_decision = "REJECTED_MANUALLY"
        self.resolved_by = admin
        self.admin_note = note
        self.resolved_at = timezone.now()
        self.save(update_fields=["admin_decision", "resolved_by", "admin_note", "resolved_at"])

    def __str__(self):
        return f"Verification for Order #{self.order_id}: {self.result} ({self.reason_code})"


class SlipEvidence(models.Model):
    """
    ไฟล์สลิปแต่ละใบที่อัปโหลดมา (ลูกค้าอาจอัปหลายรอบระหว่างที่ยัง REVIEW อยู่
    จึงแยกจาก PaymentVerification ซึ่งมีได้แค่ 1 เคส/ออเดอร์)
    """

    verification = models.ForeignKey(
        PaymentVerification, on_delete=models.CASCADE, related_name="evidences"
    )
    file = models.ImageField(upload_to="slips/")
    file_hash = models.CharField(max_length=64, unique=True, help_text="SHA256 ของไฟล์ ป้องกันใช้สลิปซ้ำ")

    # bank_code/reference มาจาก OCR (ข้อความในรูป) ไม่ใช่จาก QR payload ที่เชื่อ
    # ถือได้ — จึงใช้เป็นได้แค่ "กุญแจกันใช้ซ้ำ" (ตรวจว่าธุรกรรมจริงอันเดียวกัน
    # ถูกครอป/บีบอัดแล้วเอามาใช้ซ้ำหรือเปล่า) ไม่ใช่เงื่อนไขอนุมัติ เพราะข้อความ
    # ในรูปแก้ไขได้เหมือนกับยอดเงิน
    bank_code = models.CharField(max_length=20, blank=True, default="")
    reference = models.CharField(max_length=100, blank=True, default="")

    qr_data = models.JSONField(null=True, blank=True, help_text="ผลลัพธ์ TLV ที่ parse แล้วจาก QR (ไม่ใช่ QR ดิบ)")
    ocr_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    ocr_date = models.DateField(null=True, blank=True)
    ocr_reference = models.CharField(max_length=100, blank=True, default="")

    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            # กัน "ครอป/บีบอัดรูปแล้วเอามาใช้ซ้ำ" ซึ่ง file_hash (ข้างบน) จับ
            # ไม่ได้เพราะไบต์ของไฟล์เปลี่ยนไปแล้ว — bank_code+reference เป็น
            # composite (ไม่ unique เดี่ยวๆ) เผื่อเลข reference สั้นชนกันข้าม
            # ธนาคาร เหมือนที่ระบุไว้ในเอกสารออกแบบ
            models.UniqueConstraint(
                fields=["bank_code", "reference"],
                condition=~models.Q(reference="") & ~models.Q(bank_code=""),
                name="unique_nonblank_bank_reference",
            ),
        ]
        ordering = ["uploaded_at"]
        verbose_name_plural = "Slip evidences"

    def __str__(self):
        return f"Evidence for Order #{self.verification.order_id} ({self.uploaded_at:%Y-%m-%d %H:%M})"


class Ingredient(models.Model):
    name = models.CharField(max_length=200, unique=True)
    unit = models.CharField(max_length=50, default="กรัม", help_text="หน่วย (กรัม, ชิ้น, ลิตร ฯลฯ)")
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="ต้นทุนต่อหน่วย")
    stock_on_hand = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="คงเหลือ")
    low_stock_threshold = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="แจ้งเตือนเมื่อต่ำกว่า")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.unit})"


class ProductIngredient(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="ingredients")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="products")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="ปริมาณต่อหน่วย")

    class Meta:
        unique_together = ("product", "ingredient")
        verbose_name_plural = "Product ingredients"

    def __str__(self):
        return f"{self.product.name} → {self.ingredient.name} {self.quantity}{self.ingredient.unit}"


class AssumedIngredient(models.Model):
    """วัตถุดิบ + ราคาสมมติที่แอดมินแก้ได้ — ⚠️ ไม่ใช่ข้อมูลจากร้านจริง

    แยกต่างหากจาก ``Ingredient`` / ``ProductIngredient`` (ตารางเดิมที่เคยเก็บ
    ข้อมูลการผลิตของร้าน) เพื่อไม่ให้ค่าที่ทีมกำหนดเองปนกับข้อมูลจริง
    """
    name = models.CharField(max_length=200, unique=True)
    price_per_kg = models.DecimalField(
        max_digits=12, decimal_places=2, default=0,
        verbose_name="ราคาสมมติ (บาท/กก.)",
    )
    ratio_percent = models.DecimalField(
        max_digits=6, decimal_places=2, default=0,
        verbose_name="สัดส่วนในสูตร (%)",
    )
    is_active = models.BooleanField(default=True, verbose_name="ใช้คำนวณ")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "วัตถุดิบสมมติ (แอดมินแก้ได้)"
        verbose_name_plural = "วัตถุดิบสมมติ (แอดมินแก้ได้)"
        # สิทธิ์เฉพาะทาง — ให้เฉพาะคนที่ได้รับมอบหมายผ่าน Group ใน /admin/
        permissions = [
            ("can_edit_cost_assumptions", "Can edit assumed cost data (admin only)"),
        ]

    def __str__(self):
        return f"{self.name} ({self.price_per_kg} ฿/กก., {self.ratio_percent}%)"


class AssumedCostSetting(models.Model):
    """ค่าสมมติอื่น ๆ (กล่อง/ถุง/ค่าส่ง) ที่แอดมินแก้ได้ — key → value

    ⚠️ ค่าทั้งหมดเป็นค่าที่ทีมพัฒนากำหนดเอง ไม่ใช่ข้อมูลจากร้านจริง
    """
    key = models.CharField(max_length=50, unique=True)
    label = models.CharField(max_length=200)
    value = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]
        verbose_name = "ค่าสมมติอื่น ๆ (แอดมินแก้ได้)"
        verbose_name_plural = "ค่าสมมติอื่น ๆ (แอดมินแก้ได้)"

    def __str__(self):
        return f"{self.label} = {self.value}"


class CostAssumptionAudit(models.Model):
    """ประวัติการแก้ไขค่าสมมติ — รู้ว่าใครแก้ อะไร เมื่อไหร่ ค่าเก่า→ใหม่

    ⚠️ เก็บเฉพาะการแก้ข้อมูลสมมติ ไม่ใช่ข้อมูลร้านจริง
    """
    ACTION_CHOICES = [
        ("create", "เพิ่มวัตถุดิบ"),
        ("update", "แก้ไข"),
        ("delete", "ลบวัตถุดิบ"),
        ("setting", "แก้ค่ากล่อง/ถุง/ค่าส่ง"),
        ("reset", "คืนค่าตั้งต้น"),
    ]

    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    target_type = models.CharField(max_length=30)   # ingredient / setting / all
    target_name = models.CharField(max_length=200)
    field = models.CharField(max_length=50, blank=True)
    old_value = models.CharField(max_length=200, blank=True)
    new_value = models.CharField(max_length=200, blank=True)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, related_name="cost_assumption_edits",
    )
    changed_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-changed_at", "-id"]
        verbose_name = "ประวัติแก้ไขค่าสมมติ"
        verbose_name_plural = "ประวัติแก้ไขค่าสมมติ"

    def __str__(self):
        who = self.changed_by.username if self.changed_by else "ระบบ"
        return f"{self.changed_at:%Y-%m-%d %H:%M} · {who} · {self.get_action_display()} {self.target_name}"


class OrderItem(models.Model):

    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items"
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )

    quantity = models.PositiveIntegerField(default=1)
    with_box = models.BooleanField(default=False, verbose_name="รับพร้อมกล่อง")
    box_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    @property
    def subtotal(self):
        return self.quantity * self.price + self.box_fee_total

    @property
    def box_fee_total(self):
        return self.quantity * self.box_fee if self.with_box else 0

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"