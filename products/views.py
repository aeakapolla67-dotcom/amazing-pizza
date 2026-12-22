import hashlib
import logging
import math
import re
import secrets
from datetime import time as dtime, date
from decimal import Decimal

from django.conf import settings

logger = logging.getLogger(__name__)
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count, Sum
from django.http import JsonResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import Address, Profile
from .models import Product, CartItem, Order, OrderItem, OrderLog, Category, Review, Coupon
from .payment import promptpay_payload, generate_qr_base64
from .thai_address import THAI_PROVINCES, PROVINCE_CHOICES
from .thai_subdistricts import THAI_SUBDISTRICTS
from .thai_geo_coords import nearest_subdistrict
from .utils import get_cart
from .recommend import get_recommendations
from .search import search_products
from .shipping import calculate_shipping, FREE_SHIPPING_MIN_TRAYS
from .tasks import run_in_background

# อ่านจาก settings ที่เดียว — เดิม default ฝั่งเว็บ (0812345678) ไม่ตรงกับ ocr.py
# (0834408596) ทำให้ QR ที่ลูกค้าจ่ายกับเลขที่ระบบใช้ตรวจเป็นคนละเลข
PROMPTPAY_NUMBER = settings.PROMPTPAY_NUMBER

_REQUEST_TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def _normalise_request_token(raw):
    """Return a safe idempotency token, or '' when absent/malformed."""
    token = (raw or "").strip()
    return token if _REQUEST_TOKEN_RE.fullmatch(token) else ""


def _get_checkout_request_token(request):
    """ออก idempotency key ฝั่ง server แล้วเก็บใน session

    มากกว่า client-side key ตรงที่ 2 tab ที่โหลด checkout คนละรอบจะได้ token
    ตัวเดียวกัน → ทั้งคู่ส่งซ้ำก็สร้างได้แค่ order แรก (first-write-wins)
    ลบ token ออกจาก session หลังสร้าง order สำเร็จเพื่อให้ order ถัดไปได้ key ใหม่
    """
    token = _normalise_request_token(request.session.get("checkout_request_token"))
    if not token:
        token = _normalise_request_token(secrets.token_urlsafe(24))
        request.session["checkout_request_token"] = token
    return token


def _clear_checkout_request_token(request):
    request.session.pop("checkout_request_token", None)


def _send_order_confirmation_email(order_id, notify_email, order_msg):
    """Runs off the request thread so SMTP latency can never stall checkout."""
    try:
        send_mail(
            subject=f"ยืนยันคำสั่งซื้อ #PX{order_id} - {settings.SHOP_NAME}",
            message=order_msg,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notify_email],
            fail_silently=True,
        )
    except Exception as e:
        logger.exception("Order confirmation email failed: %s", e)


# ---------------- Helper ----------------

def cart_count(cart):
    result = CartItem.objects.filter(cart=cart).aggregate(
        total=Sum("quantity")
    )["total"]

    return result or 0


def cart_quantity(cart):
    return (
        CartItem.objects.filter(cart=cart).aggregate(total=Sum("quantity"))["total"]
        or 0
    )


def cart_total(cart):
    total = Decimal("0.00")

    items = CartItem.objects.filter(cart=cart).select_related("product")

    for item in items:
        total += Decimal(str(item.product.price)) * item.quantity
        if item.with_box:
            total += Decimal(str(item.product.box_price)) * item.quantity

    return total


def cart_mini_api(request):
    cart = get_cart(request)
    items = CartItem.objects.filter(cart=cart).select_related("product")[:5]
    data = {
        "count": cart_count(cart),
        "total": float(cart_total(cart)),
        "items": [
            {
                "id": i.id,
                "name": i.product.name,
                "qty": i.quantity,
                "price": float(i.product.price * i.quantity + (i.product.box_price * i.quantity if i.with_box else 0)),
                "box": i.with_box,
                "box_price": float(i.product.box_price),
                "min_order_qty": i.product.min_order_qty,
                "image": i.product.image.url if i.product.image else None,
            }
            for i in items
        ],
    }
    return JsonResponse(data)

# ---------------- Home ----------------

def home(request):
    cart = get_cart(request)

    def with_rating(qs):
        """คะแนน/จำนวนรีวิวมาจาก Review จริงใน DB — ไม่สร้างคะแนนปลอม"""
        return qs.annotate(
            rating_avg=Avg("reviews__rating"),
            review_count=Count("reviews", distinct=True),
        )

    featured = list(
        with_rating(Product.objects.filter(is_active=True, is_featured=True)).order_by("id")[:8]
    )
    featured_ids = [p.id for p in featured]

    # ไม่แสดงสินค้าซ้ำในหลาย section — หน้าแรกจะดูสะอาดและไม่ยัดเนื้อหาซ้ำ
    popular = list(
        with_rating(
            Product.objects.filter(is_active=True)
            .exclude(id__in=featured_ids)
            .annotate(order_count=Count("orderitem", distinct=True))
            .order_by("-order_count", "id")
        )[:8]
    )
    popular_ids = [p.id for p in popular]
    latest = list(
        with_rating(
            Product.objects.filter(is_active=True)
            .exclude(id__in=featured_ids + popular_ids)
            .order_by("-created_at", "-id")
        )[:8]
    )
    categories = Category.objects.all()

    return render(
        request,
        "products/home.html",
        {
            "products": Product.objects.filter(is_active=True),
            "featured": featured,
            "popular": popular,
            "latest": latest,
            "categories": categories,
            "cart_count": cart_count(cart),
        },
    )


# ---------------- Product ----------------

def product_suggest(request):
    q = request.GET.get("q", "").strip()
    if len(q) < 1:
        return JsonResponse([], safe=False)
    products = search_products(q)[:8]
    results = [
        {"id": p.id, "size": p.size, "name": p.name, "price": str(p.price),
         "slug": p.slug, "url": p.get_absolute_url()}
        for p in products
    ]
    return JsonResponse(results, safe=False)


def product_list(request):
    cart = get_cart(request)
    q = request.GET.get("q", "")
    sort = request.GET.get("sort", "")
    category_id = request.GET.get("category", "").strip()

    products = Product.objects.filter(is_active=True)

    if request.GET.get("promo") == "1":
        products = products.filter(is_featured=True)

    if q:
        products = search_products(q)

    if category_id.isdigit():
        products = products.filter(category_id=int(category_id))

    if sort == "price_asc":
        products = products.order_by("price", "id")
    elif sort == "price_desc":
        products = products.order_by("-price", "id")
    elif sort == "name":
        products = products.order_by("name", "id")
    elif sort == "popular":
        products = products.annotate(
            order_count=Count("orderitem", distinct=True)
        ).order_by("-order_count", "id")
    else:
        # ลำดับคงที่เสมอ กัน Pagination กระโดด/ซ้ำหน้า (UnorderedObjectListWarning)
        products = products.order_by("id")

    # คะแนน/รีวิวจาก DB จริง ให้การ์ดสินค้าใช้ร่วมกับหน้าแรก
    products = products.annotate(
        rating_avg=Avg("reviews__rating"),
        review_count=Count("reviews", distinct=True),
    )

    paginator = Paginator(products, 12)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    return render(
        request,
        "products/product_list.html",
        {
            "products": page_obj,
            "page_obj": page_obj,
            "cart_count": cart_count(cart),
            "q": q,
            "sort": sort,
            "categories": Category.objects.all(),
            "selected_category": category_id if category_id.isdigit() else "",
        },
    )

def _render_product_detail(request, product):
    cart = get_cart(request)
    recommendations = get_recommendations(product)
    reviews = product.reviews.select_related("user").all()
    user_review = None
    if request.user.is_authenticated:
        user_review = Review.objects.filter(user=request.user, product=product).first()

    if request.method == "POST" and request.user.is_authenticated:
        rating = request.POST.get("rating")
        comment = request.POST.get("comment", "")
        if rating and rating.isdigit():
            Review.objects.update_or_create(
                user=request.user,
                product=product,
                defaults={"rating": int(rating), "comment": comment},
            )
            messages.success(request, "บันทึกรีวิวแล้ว")
            return redirect(product.get_absolute_url())

    return render(request, "products/product_detail.html", {
        "product": product,
        "cart_count": cart_count(cart),
        "recommendations": recommendations,
        "reviews": reviews,
        "user_review": user_review,
        "box_price": product.box_price,
    })


def product_detail(request, size):
    # `size` ไม่ unique (เช่น มินิ 3 นิ้ว + เซ็ตมินิ มี size=3 ทั้งคู่)
    # → ใช้ .first() แทน .get() เพื่อไม่ให้ MultipleObjectsReturned → 500
    # รองรับ URL เดิม /products/<size>/ ; เพื่อเลือกสินค้าเฉพาะใบ ใช้ slug route แทน
    product = (
        Product.objects.filter(size=size, is_active=True)
        .order_by("id")
        .first()
    )
    if product is None:
        raise Http404("ไม่พบสินค้า")
    return _render_product_detail(request, product)


def product_detail_slug_redirect(request, slug):
    # slug เป็นคีย์เฉพาะ → render ตรง ๆ ไม่ redirect ไป size (size ไม่ unique)
    product = get_object_or_404(Product, slug=slug, is_active=True)
    return _render_product_detail(request, product)

# ---------------- Cart ----------------

def cart_detail(request):
    cart = get_cart(request)

    items = CartItem.objects.filter(cart=cart).select_related("product")

    total = sum((item.subtotal for item in items), Decimal("0.00"))

    return render(
        request,
        "products/cart.html",
        {
            "items": items,
            "total": total,
            "cart_count": cart_count(cart),
            "free_shipping_min_trays": FREE_SHIPPING_MIN_TRAYS,
        },
    )


# ---------------- Add ----------------

def cart_count_ajax(request):
    cart = get_cart(request)
    count = CartItem.objects.filter(cart=cart).aggregate(total=Sum("quantity"))["total"] or 0
    return JsonResponse({"count": count})


@require_POST
def add_to_cart_ajax(request, product_id):
    cart = get_cart(request)
    product = get_object_or_404(Product, id=product_id)

    try:
        qty = int(request.POST.get("qty", 1))
    except (ValueError, TypeError):
        qty = 1
    min_qty = product.min_order_qty or 1
    qty = max(1, min(qty, 999))          # ห้ามเกิน 999 + เช็ค backend
    if qty < min_qty:
        return JsonResponse(
            {"success": False, "error": f"สินค้านี้ต้องสั่งขั้นต่ำ {min_qty} แผ่น"},
            status=400,
            )

    with_box = request.POST.get("with_box") == "1" and product.box_price > 0

    with transaction.atomic():
        item, created = CartItem.objects.select_for_update().get_or_create(
            cart=cart,
            product=product,
        )
        if created:
            item.quantity = qty
        else:
            item.quantity += qty
        item.quantity = min(item.quantity, 999)   # ห้ามเกิน 999
        item.with_box = with_box
        item.save()

    item_subtotal = float(item.product.price * item.quantity)
    box_fee_total = 0
    if item.with_box:
        box_fee_total = float(item.product.box_price * item.quantity)
        item_subtotal += box_fee_total

    return JsonResponse({
        "success": True,
        "item_id": item.id,
        "quantity": item.quantity,
        "with_box": item.with_box,
        "subtotal": item_subtotal,
        "line_total": float(item.product.price * item.quantity),
        "box_fee_total": box_fee_total,
        "box_price": float(item.product.box_price),
        "total": float(cart_total(cart)),
        "cart_count": cart_count(cart),
    })

# ---------------- Minus ----------------

@require_POST
def decrease_item_ajax(request, item_id):
    cart = get_cart(request)

    with transaction.atomic():
        item = get_object_or_404(
            CartItem.objects.select_for_update(),
            id=item_id,
            cart=cart
        )

        removed = False
        with_box = item.with_box
        min_qty = item.product.min_order_qty or 1

        if min_qty > 1 and item.quantity <= min_qty:
            return JsonResponse(
                {"success": False, "error": f"สินค้านี้ต้องสั่งขั้นต่ำ {min_qty} แผ่น"},
                status=400,
            )

        if item.quantity > 1:
            item.quantity -= 1
            item.save()
        else:
            removed = True
            item.delete()

    item_subtotal = 0
    line_total = 0
    box_fee_total = 0
    if not removed:
        line_total = float(item.product.price * item.quantity)
        if with_box:
            box_fee_total = float(item.product.box_price * item.quantity)
        item_subtotal = line_total + box_fee_total

    return JsonResponse(
        {
            "success": True,
            "removed": removed,
            "quantity": 0 if removed else item.quantity,
            "subtotal": item_subtotal,
            "line_total": line_total,
            "box_fee_total": box_fee_total,
            "with_box": with_box,
            "box_price": float(item.product.box_price),
            "total": float(cart_total(cart)),
            "cart_count": cart_count(cart),
        }
    )


# ---------------- Remove ----------------

@require_POST
def remove_item_ajax(request, item_id):
    cart = get_cart(request)

    item = get_object_or_404(
        CartItem,
        id=item_id,
        cart=cart
    )

    item.delete()

    return JsonResponse(
        {
            "success": True,
            "total": float(cart_total(cart)),
            "cart_count": cart_count(cart),
        }
    )


# ---------------- Box Toggle ----------------

@require_POST
def toggle_box_ajax(request, item_id):
    cart = get_cart(request)
    with transaction.atomic():
        item = get_object_or_404(CartItem.objects.select_for_update(), id=item_id, cart=cart)
        if item.product.box_price > 0:
            item.with_box = not item.with_box
            item.save()
    item_subtotal = float(item.product.price * item.quantity)
    box_fee_total = 0
    if item.with_box:
        box_fee_total = float(item.product.box_price * item.quantity)
        item_subtotal += box_fee_total
    return JsonResponse({
        "success": True,
        "with_box": item.with_box,
        "subtotal": item_subtotal,
        "line_total": float(item.product.price * item.quantity),
        "total": float(cart_total(cart)),
        "cart_count": cart_count(cart),
        "box_fee_total": float(box_fee_total),
        "quantity": item.quantity,
        "box_price": float(item.product.box_price),
    })


# ---------------- Redirect ----------------

@require_POST
def decrease_item(request, item_id):
    item = get_object_or_404(CartItem, id=item_id, cart=get_cart(request))
    min_qty = item.product.min_order_qty or 1

    if min_qty > 1 and item.quantity <= min_qty:
        messages.error(request, f"สินค้านี้ต้องสั่งขั้นต่ำ {min_qty} แผ่น")
    elif item.quantity > 1:
        item.quantity -= 1
        item.save()
    else:
        item.delete()

    return redirect("cart_detail")

@require_POST
def remove_item(request, item_id):
    CartItem.objects.filter(id=item_id, cart=get_cart(request)).delete()
    return redirect("cart_detail")


# ---------------- Coupon ----------------

@require_POST
@login_required
def validate_coupon(request):
    code = request.POST.get("code", "").strip().upper()
    total = request.POST.get("total", "0")
    try:
        total = Decimal(total)
    except:
        total = Decimal("0")
    try:
        coupon = Coupon.objects.get(code=code, is_active=True)
        if not coupon.is_valid():
            return JsonResponse({"valid": False, "message": "คูปองหมดอายุ"})
        if total < coupon.min_order:
            return JsonResponse({"valid": False, "message": f"ยอดขั้นต่ำ {coupon.min_order} บาท"})
        discount = coupon.calculate_discount(total)
        return JsonResponse({"valid": True, "discount": float(discount), "message": f"ส่วนลด {float(discount)} บาท"})
    except Coupon.DoesNotExist:
        return JsonResponse({"valid": False, "message": "ไม่พบรหัสคูปอง"})


# ---------------- Geo lookup (ตำบล/อำเภอ/จังหวัด จากพิกัด GPS) ----------------
# ใช้ข้อมูลตำบล/อำเภอ/จังหวัดที่เก็บไว้ในระบบเราเอง (products/thai_geo_coords.py)
# ไม่พึ่งพา reverse-geocoding service ของภายนอก (เช่น Nominatim/OpenStreetMap) เลย

def api_nearest_subdistrict(request):
    try:
        lat = float(request.GET.get("lat"))
        lng = float(request.GET.get("lng"))
    except (TypeError, ValueError):
        return JsonResponse({"error": "invalid lat/lng"}, status=400)

    result = nearest_subdistrict(lat, lng)
    if not result:
        return JsonResponse({"error": "not found"}, status=404)
    return JsonResponse(result)


def api_subdistricts(request):
    province = request.GET.get("province", "")
    district = request.GET.get("district", "")
    return JsonResponse({
        "subdistricts": THAI_SUBDISTRICTS.get(province, {}).get(district, [])
    })


# ---------------- Checkout ----------------

@login_required
def checkout(request):

    cart = get_cart(request)

    items = CartItem.objects.filter(cart=cart)
    if not items.exists():
        messages.warning(request, "ไม่มีสินค้าในตะกร้า กรุณาเพิ่มสินค้าก่อนดำเนินการสั่งซื้อ")
        return redirect("cart_detail")

    if request.method == "POST":
        form_data = request.POST.dict()
        field_errors = {}

        # Idempotency: a retry (double-click, browser refresh after a timeout,
        # or a client resend) must never create a second order / second charge.
        request_token = (
            _normalise_request_token(request.POST.get("request_token"))
            or _get_checkout_request_token(request)
        )
        if request_token:
            existing_order = Order.objects.filter(
                user=request.user, request_token=request_token
            ).first()
            if existing_order:
                _clear_checkout_request_token(request)
                messages.info(
                    request,
                    "คำสั่งซื้อนี้ถูกบันทึกแล้ว กำลังพาคุณไปยังหน้าสถานะออเดอร์",
                )
                return redirect("order_success", order_id=existing_order.id)

        payment_method = request.POST.get("payment_method", "promptpay")
        if payment_method not in dict(Order.PAYMENT_METHODS):
            field_errors["payment_method"] = "กรุณาเลือกวิธีชำระเงินที่ถูกต้อง"
            return _checkout_response(request, cart, items, form_data, field_errors)
        is_pickup = payment_method == "pickup"

        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        address = ""
        province = ""

        if not is_pickup:
            address_id = request.POST.get("address_id")
            if address_id:
                try:
                    addr = Address.objects.get(pk=address_id, user=request.user)
                except Address.DoesNotExist:
                    field_errors["address_id"] = "ที่อยู่ไม่ถูกต้อง กรุณาเลือกใหม่"
                    return _checkout_response(request, cart, items, form_data, field_errors)
                addr_error = _validate_saved_address(addr)
                if addr_error:
                    field_errors["address_id"] = addr_error
                    return _checkout_response(request, cart, items, form_data, field_errors)
                name = addr.name
                phone = addr.phone
                address = addr.full_address
            else:
                province = request.POST.get("province", "").strip()
                district = request.POST.get("district", "").strip()
                subdistrict = request.POST.get("subdistrict", "").strip()
                postal_code = request.POST.get("postal_code", "").strip()
                detail = request.POST.get("detail", "").strip()
                lat = _parse_optional_coord(request.POST.get("lat"), 90.0)
                lng = _parse_optional_coord(request.POST.get("lng"), 180.0)
                address = " ".join(p for p in [detail, subdistrict, district, province, postal_code] if p)

                if not name:
                    field_errors["name"] = "กรุณากรอกชื่อผู้รับ"
                if not phone:
                    field_errors["phone"] = "กรุณากรอกเบอร์โทรศัพท์"
                elif not phone.isdigit() or len(phone) < 9 or len(phone) > 10:
                    field_errors["phone"] = "เบอร์โทรศัพท์ไม่ถูกต้อง (ต้องเป็นตัวเลข 9-10 หลัก)"
                if not province:
                    field_errors["province"] = "กรุณาเลือกจังหวัด"
                elif province not in PROVINCE_CHOICES:
                    field_errors["province"] = "จังหวัดไม่ถูกต้อง"
                elif not district:
                    field_errors["district"] = "กรุณาเลือกอำเภอ/เขต"
                elif district not in THAI_PROVINCES.get(province, []):
                    field_errors["district"] = "อำเภอ/เขตไม่ตรงกับจังหวัดที่เลือก"
                elif not subdistrict:
                    field_errors["subdistrict"] = "กรุณาเลือกตำบล/แขวง"
                else:
                    valid_subdistricts = [n for n, _z in THAI_SUBDISTRICTS.get(province, {}).get(district, [])]
                    if subdistrict not in valid_subdistricts:
                        field_errors["subdistrict"] = "ตำบล/แขวงไม่ตรงกับอำเภอที่เลือก"
                if not detail:
                    field_errors["detail"] = "กรุณากรอกรายละเอียดที่อยู่"
                if postal_code and (not postal_code.isdigit() or len(postal_code) != 5):
                    field_errors["postal_code"] = "รหัสไปรษณีย์ไม่ถูกต้อง (ต้องเป็นตัวเลข 5 หลัก)"

                if field_errors:
                    return _checkout_response(request, cart, items, form_data, field_errors)

                if name and phone and province:
                    Address.objects.create(
                        user=request.user,
                        name=name,
                        phone=phone,
                        province=province,
                        district=district,
                        subdistrict=subdistrict,
                        postal_code=postal_code,
                        detail=detail,
                        lat=lat,
                        lng=lng,
                    )
        else:
            if not name:
                field_errors["name"] = "กรุณากรอกชื่อ-นามสกุล"
            if not phone:
                field_errors["phone"] = "กรุณากรอกเบอร์โทรศัพท์"
            elif not phone.isdigit() or len(phone) < 9 or len(phone) > 10:
                field_errors["phone"] = "เบอร์โทรศัพท์ไม่ถูกต้อง (ต้องเป็นตัวเลข 9-10 หลัก)"
            if field_errors:
                return _checkout_response(request, cart, items, form_data, field_errors)

        pickup_time = None
        if is_pickup:
            pickup_str = request.POST.get("pickup_time", "").strip()
            if pickup_str:
                try:
                    h, m = pickup_str.split(":")
                    pickup_time = dtime(int(h), int(m))
                    if pickup_time < dtime(15, 0):
                        field_errors["pickup_time"] = "เวลามารับสินค้าต้องหลัง 15:00 น."
                except (ValueError, TypeError):
                    field_errors["pickup_time"] = "รูปแบบเวลาไม่ถูกต้อง"
            else:
                field_errors["pickup_time"] = "กรุณาเลือกเวลามารับสินค้า"
            if field_errors:
                return _checkout_response(request, cart, items, form_data, field_errors)

        for item in items:
            if not item.product.is_active:
                messages.error(
                    request,
                    f"{item.product.name} ถูกปิดขายแล้ว กรุณาลบออกจากตะกร้า",
                )
                return redirect("cart_detail")
            if item.quantity < (item.product.min_order_qty or 1):
                messages.error(
                    request,
                    f"{item.product.name} ต้องสั่งขั้นต่ำ {item.product.min_order_qty} แผ่น",
                )
                return redirect("cart_detail")

        total = cart_total(cart)
        total_quantity = cart_quantity(cart)
        shipping_fee = (
            Decimal("0.00") if is_pickup
            else calculate_shipping(total_quantity).fee
        )
        discount = Decimal("0.00")
        coupon_code = request.POST.get("coupon_code", "").strip().upper()

        if coupon_code:
            try:
                coupon = Coupon.objects.get(code=coupon_code, is_active=True)
                if coupon.is_valid() and total >= coupon.min_order:
                    discount = coupon.calculate_discount(total)
                else:
                    messages.warning(request, "คูปองหมดอายุหรือยอดไม่ถึงเกณฑ์")
            except Coupon.DoesNotExist:
                messages.warning(request, "รหัสคูปองไม่ถูกต้อง")

        grand_total = total + shipping_fee - discount
        if grand_total < Decimal("0"):
            grand_total = Decimal("0")

        try:
            with transaction.atomic():
                order = Order.objects.create(
                    user=request.user,
                    customer_name=name,
                    customer_phone=phone,
                    customer_address=address if not is_pickup else "รับที่ร้าน",
                    total_price=grand_total,
                    payment_method=payment_method,
                    pickup_time=pickup_time,
                    coupon_code=coupon_code,
                    discount_amount=discount,
                    shipping_fee=shipping_fee,
                    queue_date=Order.calculate_queue_date(),
                    request_token=request_token,
                )

                for item in items:
                    OrderItem.objects.create(
                        order=order,
                        product=item.product,
                        quantity=item.quantity,
                        price=item.product.price,
                        with_box=item.with_box,
                        box_fee=item.product.box_price if item.with_box else 0,
                    )

                items.delete()

                if coupon_code and discount > 0:
                    try:
                        coupon = Coupon.objects.get(code=coupon_code)
                        coupon.used_count += 1
                        coupon.save(update_fields=["used_count"])
                    except Coupon.DoesNotExist:
                        pass

                OrderLog.objects.create(
                    order=order,
                    status_from="",
                    status_to="pending",
                    note=f"สร้างออเดอร์ ({dict(Order.PAYMENT_METHODS).get(payment_method, payment_method)})",
                )
        except IntegrityError:
            # Two requests with the same token arrived together. The DB unique
            # constraint picks one winner; the loser follows that order instead
            # of creating a duplicate (and never charges the customer twice).
            existing_order = Order.objects.filter(
                user=request.user, request_token=request_token
            ).first()
            if existing_order:
                _clear_checkout_request_token(request)
                messages.info(
                    request,
                    "คำสั่งซื้อนี้ถูกบันทึกแล้ว กำลังพาคุณไปยังหน้าสถานะออเดอร์",
                )
                return redirect("order_success", order_id=existing_order.id)
            raise

        _clear_checkout_request_token(request)
        profile = Profile.objects.filter(user=request.user).first()
        notify_email = (profile.notification_email if profile and profile.notification_email
                        else request.user.email)

        orders_url = request.build_absolute_uri(reverse("my_orders"))
        order_msg = (
            f"สวัสดี {order.customer_name}\n\n"
            f"ขอบคุณสำหรับคำสั่งซื้อ!\n"
            f"หมายเลขคำสั่งซื้อ: PX{order.id}\n"
            f"ยอดรวม: {order.total_price} บาท\n"
            f"วิธีชำระ: {dict(Order.PAYMENT_METHODS).get(payment_method, payment_method)}\n\n"
        )
        if is_pickup:
            order_msg += (
                f"📍 รับที่ร้าน: {settings.SHOP_ADDRESS}\n"
                f"🗺️ แผนที่: {settings.SHOP_MAPS_URL}\n"
                f"⏰ เวลาที่นัดหมาย: {pickup_time.strftime('%H:%M')} น.\n\n"
            )
        else:
            order_msg += f"📦 ที่อยู่จัดส่ง:\n{order.customer_address}\n\n"
        order_msg += (
            f"📞 เบอร์โทร: {order.customer_phone}\n\n"
            f"สามารถติดตามสถานะได้ที่: {orders_url}\n\n"
            f"ขอบคุณที่ใช้บริการ {settings.SHOP_NAME} 🍕\n\n"
            f"─────\n"
            f"💬 สงสัยอะไรเกี่ยวกับออเดอร์? แชทกับ AI ผู้ช่วยได้ที่เว็บร้าน!"
        )

        if profile and profile.email_enabled:
            # อย่าให้ SMTP latency มาค้างหน้า checkout — ส่งหลัง commit เสมอ
            transaction.on_commit(
                lambda: run_in_background(
                    _send_order_confirmation_email,
                    order.id,
                    notify_email,
                    order_msg,
                )
            )

        return redirect("order_success", order_id=order.id)

    return _checkout_response(request, cart, items)


def _parse_optional_coord(raw, limit):
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(value) or abs(value) > limit:
        return None
    return value


def _validate_saved_address(addr):
    """ตรวจที่อยู่เดิมก่อนใช้จัดส่ง กันข้อมูลเก่าที่ขาดอำเภอ/ตำบล/รายละเอียดหลุดไปในออเดอร์"""
    name = (addr.name or "").strip()
    phone = (addr.phone or "").strip()
    province = (addr.province or "").strip()
    district = (addr.district or "").strip()
    subdistrict = (addr.subdistrict or "").strip()
    detail = (addr.detail or "").strip()
    postal_code = (addr.postal_code or "").strip()

    if not (name and phone and province and district and subdistrict and detail):
        return "ที่อยู่ที่เลือกไม่ครบถ้วน (ต้องมีชื่อ เบอร์โทร จังหวัด อำเภอ ตำบล และรายละเอียด) กรุณาแก้ไขที่อยู่หรือใช้ที่อยู่ใหม่"
    if province not in THAI_PROVINCES or district not in THAI_PROVINCES.get(province, []):
        return "ที่อยู่ที่เลือกไม่ถูกต้อง กรุณาแก้ไขที่อยู่หรือใช้ที่อยู่ใหม่"
    valid_subdistricts = [n for n, _z in THAI_SUBDISTRICTS.get(province, {}).get(district, [])]
    if subdistrict not in valid_subdistricts:
        return "ตำบล/อำเภอของที่อยู่ที่เลือกไม่ตรงกัน กรุณาแก้ไขที่อยู่หรือใช้ที่อยู่ใหม่"
    if not phone.isdigit() or not (9 <= len(phone) <= 10):
        return "เบอร์โทรในที่อยู่ที่เลือกไม่ถูกต้อง กรุณาแก้ไขที่อยู่หรือใช้ที่อยู่ใหม่"
    if postal_code and (not postal_code.isdigit() or len(postal_code) != 5):
        return "รหัสไปรษณีย์ในที่อยู่ที่เลือกไม่ถูกต้อง กรุณาแก้ไขที่อยู่หรือใช้ที่อยู่ใหม่"
    return ""


def _checkout_response(request, cart, items, form_data=None, field_errors=None):
    addresses = Address.objects.filter(user=request.user).order_by("-is_default", "-created_at", "-id")
    fresh_load = form_data is None
    total = cart_total(cart)

    if fresh_load:
        # Fresh page load (not a re-rendered form after a validation error) —
        # prefill name/phone from the customer's last order so pickup checkout
        # doesn't make a returning customer retype them every time.
        last_order = Order.objects.filter(user=request.user).order_by("-created_at", "-id").first()
        profile = Profile.objects.filter(user=request.user).first()
        default_name = (last_order.customer_name if last_order else "") or request.user.get_full_name() or request.user.username
        default_phone = (last_order.customer_phone if last_order else "") or (profile.phone if profile else "")
        form_data = {"name": default_name, "phone": default_phone}

    # ออก token จาก server ฝั่งเดียว (JS แค่คัดลอกไปส่งกลับ) — 2 tab ได้ตัวเดียวกัน
    form_data = dict(form_data)
    form_data["request_token"] = _get_checkout_request_token(request)

    selected_address_id = str(form_data.get("address_id") or "")
    if fresh_load and not selected_address_id:
        default_address = addresses.filter(is_default=True).first() or addresses.first()
        if default_address:
            selected_address_id = str(default_address.pk)
    form_data["address_id"] = selected_address_id

    payment_method = form_data.get("payment_method", "promptpay")
    is_pickup = payment_method == "pickup"
    quantity = cart_quantity(cart)
    shipping = calculate_shipping(quantity)
    shipping_fee = Decimal("0.00") if is_pickup else shipping.fee
    grand_total = total + shipping_fee

    return render(
        request,
        "products/checkout.html",
        {
            "items": items,
            "total": total,
            "shipping_fee": shipping_fee,
            "grand_total": grand_total,
            "cart_count": cart_count(cart),
            "cart_quantity": quantity,
            "addresses": addresses,
            "selected_address_id": selected_address_id,
            "provinces": PROVINCE_CHOICES,
            "all_districts": THAI_PROVINCES,
            "form_data": form_data,
            "field_errors": field_errors,
            "payment_methods": Order.PAYMENT_METHODS,
            "cart_subtotal": total,
            "free_shipping_min_trays": FREE_SHIPPING_MIN_TRAYS,
        },
    )

@login_required
def order_success(request, order_id):
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    qr_b64 = None
    if order.payment_method == "promptpay":
        payload = promptpay_payload(PROMPTPAY_NUMBER, float(order.total_price))
        qr_b64 = generate_qr_base64(payload)
    return render(request, "products/success.html", {"order": order, "qr_b64": qr_b64})


@login_required
def my_orders(request):
    orders = Order.objects.filter(user=request.user).order_by("-created_at", "-id")
    return render(request, "products/my_orders.html", {"orders": orders})


@login_required
@require_POST
def order_cancel(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    if order.status != "pending":
        messages.error(request, "ไม่สามารถยกเลิกออเดอร์ที่ชำระเงินแล้วหรือกำลังจัดส่งได้")
        return redirect("order_detail", pk=order.pk)
    order.status = "cancelled"
    order.save(update_fields=["status"])
    messages.success(request, f"ยกเลิกออเดอร์ #PX{order.id} แล้ว")
    return redirect("my_orders")


@login_required
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    qr_b64 = None
    if order.payment_method == "promptpay":
        payload = promptpay_payload(PROMPTPAY_NUMBER, float(order.total_price))
        qr_b64 = generate_qr_base64(payload)
    addresses = Address.objects.filter(user=request.user) if request.user.is_authenticated else []

    if request.method == "POST" and request.POST.get("action") == "update_address":
        if order.payment_method == "pickup":
            messages.error(request, "ไม่สามารถแก้ไขที่อยู่สำหรับออเดอร์ที่รับที่ร้าน")
            return redirect("order_detail", pk=order.pk)
        if order.status != "pending":
            messages.error(request, "ไม่สามารถแก้ไขที่อยู่หลังยืนยันการชำระเงินแล้ว")
            return redirect("order_detail", pk=order.pk)
        name = request.POST.get("name", "").strip()
        phone = request.POST.get("phone", "").strip()
        province = request.POST.get("province", "").strip()
        district = request.POST.get("district", "").strip()
        subdistrict = request.POST.get("subdistrict", "").strip()
        postal_code = request.POST.get("postal_code", "").strip()
        detail = request.POST.get("detail", "").strip()
        lat = request.POST.get("lat") or None
        lng = request.POST.get("lng") or None
        if not name or not phone or not province or not detail:
            messages.error(request, "กรุณากรอกข้อมูลให้ครบถ้วน")
            return redirect("order_detail", pk=order.pk)
        if not phone.isdigit() or len(phone) < 9 or len(phone) > 10:
            messages.error(request, "เบอร์โทรศัพท์ไม่ถูกต้อง (ต้องเป็นตัวเลข 9-10 หลัก)")
            return redirect("order_detail", pk=order.pk)
        if province not in THAI_PROVINCES:
            messages.error(request, "จังหวัดไม่ถูกต้อง")
            return redirect("order_detail", pk=order.pk)
        if district and district not in THAI_PROVINCES.get(province, []):
            messages.error(request, "อำเภอ/เขตไม่ตรงกับจังหวัดที่เลือก")
            return redirect("order_detail", pk=order.pk)
        if district and subdistrict:
            valid_subdistricts = [n for n, _z in THAI_SUBDISTRICTS.get(province, {}).get(district, [])]
            if subdistrict not in valid_subdistricts:
                messages.error(request, "ตำบล/แขวงไม่ตรงกับอำเภอที่เลือก")
                return redirect("order_detail", pk=order.pk)
        address = " ".join(p for p in [detail, subdistrict, district, province, postal_code] if p)
        order.customer_name = name
        order.customer_phone = phone
        order.customer_address = address
        order.save(update_fields=["customer_name", "customer_phone", "customer_address"])
        Address.objects.create(
            user=request.user,
            name=name,
            phone=phone,
            province=province,
            district=district,
            subdistrict=subdistrict,
            postal_code=postal_code,
            detail=detail,
            lat=lat,
            lng=lng,
        )
        OrderLog.objects.create(
            order=order,
            status_from=order.status,
            status_to=order.status,
            note="📝 แก้ไขที่อยู่จัดส่ง",
        )
        messages.success(request, "แก้ไขที่อยู่จัดส่งเรียบร้อยแล้ว")
        return redirect("order_detail", pk=order.pk)

    return render(request, "products/order_detail.html", {
        "order": order,
        "qr_b64": qr_b64,
        "addresses": addresses,
        "provinces": PROVINCE_CHOICES,
        "all_districts": THAI_PROVINCES,
    })


def _sha256_of_upload(upload):
    """อ่าน stream ของไฟล์ที่อัปโหลดแล้วคำนวณ hash (เลื่อนกลับตอนต้นเสมอ)"""
    digest = hashlib.sha256()
    for chunk in upload.chunks():
        digest.update(chunk)
    upload.seek(0)
    return digest.hexdigest()


def _same_slip_file(stored, uploaded):
    """เทียบสลิปที่ส่งซ้ำกับไฟล์เดิมที่บันทึกไว้ (กัน double-click/ refresh)"""
    try:
        new_hash = _sha256_of_upload(uploaded)
        stored.open("rb")
        try:
            digest = hashlib.sha256()
            for chunk in stored.chunks():
                digest.update(chunk)
            return digest.hexdigest() == new_hash
        finally:
            stored.close()
            uploaded.seek(0)
    except (OSError, ValueError):
        return False


def _validate_slip_upload(upload):
    """ตรวจไฟล์สลิปก่อนบันทึก — คืนข้อความ error (ไทย) หรือ None ถ้าใช้ได้

    Django ไม่จำกัดขนาดไฟล์อัปโหลดให้เอง (ไฟล์ใหญ่จะถูกเขียนลง temp ก่อน view
    ทำงาน) จึงต้องเช็ก size/content-type และเปิดรูปจริงด้วย Pillow ก่อนเอาไป
    บันทึกหรือส่งให้ OCR/OpenCV
    """
    max_bytes = getattr(settings, "SLIP_MAX_UPLOAD_BYTES", 5 * 1024 * 1024)
    if upload.size > max_bytes:
        return f"ไฟล์สลิปใหญ่เกินไป (สูงสุด {max_bytes // (1024 * 1024)} MB)"

    allowed = getattr(
        settings,
        "SLIP_ALLOWED_CONTENT_TYPES",
        ("image/jpeg", "image/jpg", "image/png", "image/webp"),
    )
    if upload.content_type not in allowed:
        return "ไฟล์สลิปต้องเป็นรูปภาพ JPG, PNG หรือ WEBP เท่านั้น"

    try:
        from PIL import Image

        upload.seek(0)
        with Image.open(upload) as image:
            image.verify()
    except Exception:
        return "ไฟล์ที่อัปโหลดไม่ใช่รูปภาพที่ถูกต้อง"
    finally:
        try:
            upload.seek(0)
        except Exception:
            pass

    return None


@login_required
def notify_payment(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    if order.payment_method != "promptpay":
        messages.error(request, "ไม่สามารถแจ้งชำระสำหรับคำสั่งซื้อแบบนี้")
        return redirect("order_detail", pk=order.pk)
    if request.method == "POST" and request.FILES.get("slip"):
        uploaded = request.FILES["slip"]

        upload_error = _validate_slip_upload(uploaded)
        if upload_error:
            messages.error(request, f"❌ {upload_error}")
            return redirect("order_detail", pk=order.pk)

        # First-write-wins: ถ้าแจ้งสลิปไปแล้ว (หรือจ่ายสำเร็จแล้ว) การกดซ้ำ/เน็ตช้า
        # ต้องไม่ทับหลักฐานเดิม และต้องไม่นับเป็นการจ่ายรอบที่สอง
        already_paid = order.status in ("paid", "shipping", "completed") or bool(order.slip_verified_at)
        if order.payment_slip and (already_paid or _same_slip_file(order.payment_slip, uploaded)):
            messages.info(
                request,
                "📄 สลิปใบนี้ถูกบันทึกแล้ว (ใช้หลักฐานที่ส่งครั้งแรก) "
                "ไม่ต้องกดซ้ำครับ หากตรวจสอบแล้วไม่ถูกต้องกรุณาติดต่อร้าน",
            )
            return redirect("order_detail", pk=order.pk)

        order.payment_slip = uploaded
        order.save()

        OrderLog.objects.create(
            order=order,
            status_from=order.status,
            status_to=order.status,
            note="📤 อัปโหลดสลิป",
        )

        try:
            from .ocr import auto_verify_payment
            result = auto_verify_payment(order, order.payment_slip.path)
            if result == "rejected":
                messages.error(request, "❌ สลิปไม่ผ่านการตรวจสอบ (ซ้ำ/ยอดไม่ตรง/เก่าเกิน) กรุณาติดต่อร้านค้า")
                try:
                    from .notify import notify_admin_payment
                    notify_admin_payment(order, request)
                except Exception as e:
                    logger.exception("notify_admin_payment failed: %s", e)
            elif result == "verified":
                messages.success(request, "✅ ตรวจสอบสลิปเรียบร้อย ยืนยันการชำระเงินแล้ว")
                try:
                    from .notify import notify_admin_new_order
                    notify_admin_new_order(order, request)
                except Exception as e:
                    logger.exception("notify_admin_new_order failed: %s", e)
            else:
                messages.info(request, "📄 แจ้งสลิปแล้ว รอการยืนยันจากร้านค้า")
                try:
                    from .notify import notify_admin_payment
                    notify_admin_payment(order, request)
                except Exception as e:
                    logger.exception("notify_admin_payment failed: %s", e)
        except Exception as e:
            logger.exception("OCR auto-verify failed: %s", e)
            messages.info(request, "📄 แจ้งสลิปแล้ว รอการยืนยันจากร้านค้า")
            try:
                from .notify import notify_admin_payment
                notify_admin_payment(order, request)
            except Exception as e:
                logger.exception("notify_admin_payment failed: %s", e)
    return redirect("order_detail", pk=order.pk)


@login_required
def order_invoice(request, pk):
    order = get_object_or_404(Order, pk=pk, user=request.user)
    return render(request, "products/invoice.html", {"order": order})


@require_POST
def increase_item_ajax(request, item_id):
    cart = get_cart(request)

    with transaction.atomic():
        item = get_object_or_404(CartItem.objects.select_for_update(), id=item_id, cart=cart)
        item.quantity += 1
        item.quantity = min(item.quantity, 999)   # ห้ามเกิน 999
        item.save()

    line_total = float(item.product.price * item.quantity)
    box_fee_total = 0
    if item.with_box:
        box_fee_total = float(item.product.box_price * item.quantity)
    item_subtotal = line_total + box_fee_total

    return JsonResponse({
        "success": True,
        "quantity": item.quantity,
        "subtotal": item_subtotal,
        "line_total": line_total,
        "box_fee_total": box_fee_total,
        "with_box": item.with_box,
        "box_price": float(item.product.box_price),
        "total": float(cart_total(cart)),
        "cart_count": cart_count(cart),
    })


# ---------------- Set Quantity (กรอกเอง / +− ค้าง) ----------------

@require_POST
def set_quantity_ajax(request, item_id):
    cart = get_cart(request)
    raw = (request.POST.get("quantity") or "").strip()
    try:
        quantity = int(raw)
    except (TypeError, ValueError):
        return JsonResponse(
            {"success": False, "error": "จำนวนต้องเป็นตัวเลขจำนวนเต็ม"},
            status=400,
        )

    with transaction.atomic():
        item = get_object_or_404(CartItem.objects.select_for_update(), id=item_id, cart=cart)
        min_qty = item.product.min_order_qty or 1
        if quantity < min_qty:
            return JsonResponse(
                {"success": False, "error": f"สินค้านี้ต้องสั่งขั้นต่ำ {min_qty} แผ่น", "quantity": item.quantity},
                status=400,
            )
        item.quantity = min(quantity, 999)   # ห้ามเกิน 999
        item.save()

    line_total = float(item.product.price * item.quantity)
    box_fee_total = 0.0
    if item.with_box:
        box_fee_total = float(item.product.box_price * item.quantity)
    item_subtotal = line_total + box_fee_total

    return JsonResponse({
        "success": True,
        "quantity": item.quantity,
        "subtotal": item_subtotal,
        "line_total": line_total,
        "box_fee_total": box_fee_total,
        "with_box": item.with_box,
        "box_price": float(item.product.box_price),
        "total": float(cart_total(cart)),
        "cart_count": cart_count(cart),
    })