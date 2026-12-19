import logging
import re

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import render, get_object_or_404
from django.views.decorators.http import require_POST
from django.conf import settings

from .admin_views import admin_required
from .ai_customer import chat_stream
from .ai_admin import analyze_reviews, admin_chat_stream
from .models import Review, Product, CartItem
from .rate_limit import rate_limit
from .utils import get_cart

logger = logging.getLogger(__name__)

# ป้องกัน (1) ค่าใช้จ่าย/quota Gemini บาน และ (2) prompt-injection แบบยัด
# ข้อความยาวๆ — ไม่มีมนุษย์คนไหนพิมพ์คำถามร้านพิซซ่ายาวขนาดนี้จริง
MAX_CHAT_MESSAGE_LENGTH = 500

# จำนวนสูงสุดต่อสินค้าหนึ่งรายการ — ต้องตรงกับเพดานใน cart (views.py: min(..., 999))
MAX_ITEM_QTY = 999


def _clamp_qty(raw):
    try:
        qty = int(raw)
    except (TypeError, ValueError):
        return 0
    return max(1, min(qty, MAX_ITEM_QTY)) if qty > 0 else 0


def _by_user(request):
    return f"user:{request.user.id}"


def _extract_orders_from_message(message):
    products = Product.objects.filter(is_active=True)
    product_map = {p.name: p.id for p in products}
    results = []

    # ── จับคู่ชื่อสินค้าเต็ม + alias ──
    names = sorted(product_map.keys(), key=len, reverse=True)
    taken = []

    for name in names:
        idx = message.find(name)
        match_len = len(name)
        if idx == -1:
            norm = name.replace(" ", "")
            alias = norm.replace("พิซซ่า", "").replace("ขนาด", "")
            idx = message.find(norm)
            match_len = len(norm)
            if idx == -1:
                idx = message.find(alias)
                match_len = len(alias)
        if idx == -1:
            continue

        # เช็คว่าซ้ำกับที่ match ไปแล้วมั้ย
        skip = False
        for s, e in taken:
            if s <= idx < e:
                skip = True
                break
        if skip:
            continue

        rest = message[idx + match_len:]
        m = re.match(r"\s*(?:จำนวน)?\s*(\d+)", rest)
        if m:
            qty = _clamp_qty(m.group(1))
            if qty:
                results.append({"id": product_map[name], "qty": qty})
                taken.append((idx, idx + match_len + m.end()))

    # ── ถ้ายังไม่เจอ ให้ลองจับคู่ขนาดตรงๆ (เช่น "8นิ้ว", "10นิ้ว") ──
    if not results:
        size_map = {}
        for p in products:
            import re as _re
            m = _re.search(r"(\d+)\s*นิ้ว", p.name)
            if m:
                size_map[int(m.group(1))] = p.id

        m = re.search(r"(?:แป้ง)?\s*(\d+)\s*นิ้ว\s*(?:จำนวน)?\s*(\d+)", message)
        if m:
            size = int(m.group(1))
            qty = _clamp_qty(m.group(2))
            if size in size_map and qty:
                results.append({"id": size_map[size], "qty": qty})

    return results


@require_POST
@login_required
@rate_limit(
    "ai_chat",
    max_requests=20,
    window=300,
    min_interval=2,       # ห้ามยิงถี่กว่า 1 ครั้ง/2 วิ — เร็วกว่านี้ไม่ใช่คนพิมพ์แน่นอน
    key_func=_by_user,    # แยกตาม user ไม่ใช่ IP (คนละคนอาจใช้ wifi เดียวกัน)
    json_response=True,
)
def chat_api(request):
    import json
    try:
        data = json.loads(request.body)
        message = data.get("message", "").strip()
        history = data.get("history", [])
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"error": "Invalid request"}, status=400)

    if not message:
        return JsonResponse({"error": "Message is required"}, status=400)

    if len(message) > MAX_CHAT_MESSAGE_LENGTH:
        return JsonResponse({"error": f"ข้อความยาวเกินไป (สูงสุด {MAX_CHAT_MESSAGE_LENGTH} ตัวอักษร)"}, status=400)

    # ── Add items to cart from message ──
    cart_added = False
    orders = _extract_orders_from_message(message)
    if orders:
        cart = get_cart(request)
        if cart:
            for o in orders:
                with transaction.atomic():
                    item, created = CartItem.objects.select_for_update().get_or_create(
                        cart=cart, product_id=o["id"],
                        defaults={"quantity": o["qty"]},
                    )
                    if not created:
                        item.quantity = min(item.quantity + o["qty"], MAX_ITEM_QTY)
                        item.save(update_fields=["quantity"])
            cart_added = True

    user = request.user

    def event_stream():
        yield f"data: {json.dumps({'type': 'meta', 'cart_added': cart_added})}\n\n"
        try:
            for chunk in chat_stream(message, history, user=user, cart_added=cart_added):
                yield f"data: {json.dumps({'type': 'chunk', 'text': chunk})}\n\n"
        except Exception:
            logger.exception("AI chat stream errored in view")
            from django.conf import settings
            fallback = f"ขอโทษครับ ระบบขัดข้องเล็กน้อย กรุณาลองใหม่หรือโทร {settings.SHOP_PHONE}"
            yield f"data: {json.dumps({'type': 'chunk', 'text': fallback})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"  # nginx: don't buffer the whole reply before sending
    return response


@admin_required
def admin_chat_view(request):
    from django.utils import timezone
    from django.db.models import Sum, Count
    from .models import Order, Product, OrderItem

    now = timezone.localtime(timezone.now())
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    today_orders = Order.objects.filter(created_at__gte=today_start)
    today_revenue = today_orders.aggregate(s=Sum("total_price"))["s"] or 0
    today_count = today_orders.count()
    pending_count = Order.objects.filter(status="pending").count()
    total_products = Product.objects.filter(is_active=True).count()

    top_products = (
        OrderItem.objects.values("product__name")
        .annotate(total_qty=Sum("quantity"))
        .order_by("-total_qty")[:5]
    )

    return render(request, "products/admin/admin_chat.html", {
        "section": "ai_chat",
        "stats": {
            "today_revenue": today_revenue,
            "today_orders": today_count,
            "pending_orders": pending_count,
            "total_products": total_products,
            "top_products": list(top_products),
        },
    })


@admin_required
@require_POST
@rate_limit(
    "ai_admin_chat",
    max_requests=30,
    window=300,
    min_interval=1,
    key_func=_by_user,
    json_response=True,
)
def admin_chat_api(request):
    import json
    try:
        data = json.loads(request.body)
        message = data.get("message", "").strip()
        history = data.get("history", [])
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"error": "Invalid request"}, status=400)

    if not message:
        return JsonResponse({"error": "Message is required"}, status=400)

    if len(message) > MAX_CHAT_MESSAGE_LENGTH:
        return JsonResponse({"error": f"ข้อความยาวเกินไป (สูงสุด {MAX_CHAT_MESSAGE_LENGTH} ตัวอักษร)"}, status=400)

    def event_stream():
        try:
            for chunk in admin_chat_stream(message, history):
                yield f"data: {json.dumps({'type': 'chunk', 'text': chunk})}\n\n"
        except Exception:
            logger.exception("Admin chat stream errored in view")
            yield f"data: {json.dumps({'type': 'chunk', 'text': '😅 ขอโทษครับ ระบบขัดข้อง กรุณาลองใหม่'})}\n\n"
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response


@admin_required
def review_analysis(request):
    reviews = Review.objects.select_related("user", "product").all().order_by("-created_at", "-id")
    reviews_data = [
        {
            "user": r.user.username,
            "rating": r.rating,
            "comment": r.comment,
            "product": r.product.name,
        }
        for r in reviews
    ]

    analysis = None
    if reviews_data:
        analysis = analyze_reviews(reviews_data)

    return render(request, "products/admin/review_analysis.html", {
        "reviews": reviews,
        "analysis": analysis,
        "section": "reviews",
    })



