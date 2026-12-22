import csv
import logging
from functools import wraps
from decimal import Decimal, InvalidOperation
from datetime import timedelta, datetime as dt
from calendar import month_name

from django.contrib.admin.views.decorators import staff_member_required

logger = logging.getLogger(__name__)
from django.contrib.auth.models import Permission, User
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import models
from django.db.models import Count, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    Product, Order, OrderItem, OrderLog, Category, Review,
    AssumedIngredient, AssumedCostSetting, CostAssumptionAudit,
)
from .notify import notify_customer_status_change
from .thai_address import THAI_PROVINCES, PROVINCE_CHOICES
from .forecast import get_all_forecasts, get_historical_data
from .production_plan import build_plan
from .cost_model import (
    ADMIN_ONLY_NOTE, DATA_DISCLAIMER, SETTING_DEFAULTS, ZERO,
    dough_cost_per_gram, estimate_order, estimate_product,
    load_cost_settings, seed_defaults,
)


PAID_STATUSES = ["paid", "shipping", "completed"]


def admin_required(view_func):
    """เฉพาะแอดมิน/เจ้าของร้าน (is_superuser) เท่านั้น."""
    @wraps(view_func)
    @staff_member_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_superuser:
            messages.error(request, "คุณไม่มีสิทธิ์เข้าถึงข้อมูลส่วนนี้")
            return redirect("admin_dashboard")
        return view_func(request, *args, **kwargs)
    return _wrapped


def cost_editor_required(view_func):
    """แอดมิน/เจ้าของร้าน + can_edit_cost_assumptions เท่านั้น."""
    @wraps(view_func)
    @admin_required
    def _wrapped(request, *args, **kwargs):
        if not request.user.has_perm("products.can_edit_cost_assumptions"):
            messages.error(request, "คุณไม่มีสิทธิ์แก้ไขข้อมูลต้นทุน–กำไร")
            return redirect("admin_dashboard")
        return view_func(request, *args, **kwargs)
    return _wrapped


def log_cost_change(request, action, target_type, target_name, field="", old="", new="", note=""):
    """บันทึกประวัติแก้ไขค่าสมมติว่าใครแก้ อะไร เมื่อไหร่ ค่าเก่า→ค่าใหม่"""
    CostAssumptionAudit.objects.create(
        action=action,
        target_type=target_type,
        target_name=target_name,
        field=field,
        old_value=str(old),
        new_value=str(new),
        changed_by=request.user if request.user.is_authenticated else None,
        note=note,
    )


@staff_member_required
def dashboard(request):
    today = timezone.localdate()
    orders_today = Order.objects.filter(created_at__date=today, status__in=PAID_STATUSES)
    pending_count = Order.objects.filter(status="pending").count()
    paid_count = Order.objects.filter(status="paid").count()
    shipping_count = Order.objects.filter(status="shipping").count()

    pending_slips = Order.objects.filter(
        status="pending", payment_slip__isnull=False
    ).count()

    # ── กำไรขั้นต้น “ค่าสมมติ” (แอดมินเท่านั้น — ไม่โชว์หน้าร้าน) ──
    # ราคาขาย/น้ำหนักแป้งเป็นข้อมูลจริงในระบบ; ต้นทุนวัตถุดิบ-บรรจุภัณฑ์-ขนส่งเป็นค่าสมมติ
    # อ่านจากตารางที่แอดมินแก้ได้ (ยังไม่มีแถว → ใช้ค่าตั้งต้นใน cost_model)
    is_admin = request.user.is_superuser
    est_revenue = est_profit = est_cost = 0
    if is_admin:
        cost_settings = load_cost_settings()
        cost_per_gram = dough_cost_per_gram()
        estimates = [
            estimate_order(order, cost_settings, cost_per_gram)
            for order in orders_today.prefetch_related("items__product")
        ]
        est_revenue = sum((e.total_revenue for e in estimates), 0)
        est_profit = sum((e.gross_profit for e in estimates), 0)
        est_cost = sum((e.total_cost for e in estimates), 0)

    stats = {
        "orders_today": orders_today.count(),
        "revenue_today": orders_today.aggregate(s=Sum("total_price"))["s"] or 0,
        "pending": pending_count,
        "pending_slips": pending_slips,
        "paid": paid_count,
        "shipping": shipping_count,
        "total_orders": Order.objects.filter(status__in=PAID_STATUSES).count(),
        "total_products": Product.objects.filter(is_active=True).count(),
        "estimated_revenue_today": est_revenue,
        "estimated_cost_today": est_cost,
        "estimated_profit_today": est_profit,
        "estimated_margin_today": (est_profit / est_revenue * 100) if est_revenue else 0,
        "cost_disclaimer": DATA_DISCLAIMER,
        "admin_only_note": ADMIN_ONLY_NOTE,
    }

    # ── Chart data: Daily (last 7 days) ──
    daily_labels, daily_orders, daily_revenue = [], [], []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        qs = Order.objects.filter(created_at__date=d, status__in=PAID_STATUSES)
        daily_labels.append(d.strftime("%d/%m"))
        daily_orders.append(qs.count())
        daily_revenue.append(float(qs.aggregate(s=Sum("total_price"))["s"] or 0))

    # ── Chart data: Monthly (last 12 months) ──
    monthly_labels, monthly_orders, monthly_revenue = [], [], []
    for i in range(11, -1, -1):
        m = today.month - i
        y = today.year
        while m < 1:
            m += 12; y -= 1
        qs = Order.objects.filter(created_at__year=y, created_at__month=m, status__in=PAID_STATUSES)
        monthly_labels.append(f"{month_name[m][:3]} {str(y)[2:]}")
        monthly_orders.append(qs.count())
        monthly_revenue.append(float(qs.aggregate(s=Sum("total_price"))["s"] or 0))

    # ── Chart data: Yearly ──
    years = Order.objects.filter(status__in=PAID_STATUSES).dates("created_at", "year")
    yearly_labels, yearly_orders, yearly_revenue = [], [], []
    for y in years:
        qs = Order.objects.filter(created_at__year=y.year, status__in=PAID_STATUSES)
        yearly_labels.append(str(y.year))
        yearly_orders.append(qs.count())
        yearly_revenue.append(float(qs.aggregate(s=Sum("total_price"))["s"] or 0))

    # ── Status breakdown ──
    status_labels = ["รอชำระ", "ชำระแล้ว", "กำลังจัดส่ง", "สำเร็จ", "ยกเลิก"]
    status_keys = ["pending", "paid", "shipping", "completed", "cancelled"]
    status_colors = ["#ffc107", "#0dcaf0", "#0d6efd", "#198754", "#6c757d"]
    status_counts = []
    for k in status_keys:
        status_counts.append(Order.objects.filter(status=k).count())

    chart_data = {
        "daily": {"labels": daily_labels, "orders": daily_orders, "revenue": daily_revenue},
        "monthly": {"labels": monthly_labels, "orders": monthly_orders, "revenue": monthly_revenue},
        "yearly": {"labels": yearly_labels, "orders": yearly_orders, "revenue": yearly_revenue},
        "status": {"labels": status_labels, "counts": status_counts, "colors": status_colors},
    }

    recent_orders = Order.objects.order_by("-created_at", "-id")[:10]

    return render(request, "products/admin/dashboard.html", {
        "stats": stats,
        "chart_data": chart_data,
        "recent_orders": recent_orders,
        "section": "dashboard",
        "is_admin": is_admin,
    })


@staff_member_required
def chart_data_api(request):
    start = request.GET.get("start", "")
    end = request.GET.get("end", "")
    try:
        start_date = dt.strptime(start, "%Y-%m-%d").date()
        end_date = dt.strptime(end, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid date format"}, status=400)

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    labels, orders, revenue = [], [], []
    current = start_date
    while current <= end_date:
        qs = Order.objects.filter(created_at__date=current)
        rev_qs = qs.filter(status__in=PAID_STATUSES)
        labels.append(current.strftime("%d/%m"))
        orders.append(qs.count())
        revenue.append(float(rev_qs.aggregate(s=Sum("total_price"))["s"] or 0))
        current += timedelta(days=1)

    status_keys = ["pending", "paid", "shipping", "completed", "cancelled"]
    status_labels = ["รอชำระ", "ชำระแล้ว", "กำลังจัดส่ง", "สำเร็จ", "ยกเลิก"]
    status_colors = ["#ffc107", "#0dcaf0", "#0d6efd", "#198754", "#6c757d"]
    status_counts = []
    for k in status_keys:
        status_counts.append(Order.objects.filter(status=k).count())

    return JsonResponse({
        "labels": labels,
        "orders": orders,
        "revenue": revenue,
        "status": {"labels": status_labels, "counts": status_counts, "colors": status_colors},
    })


@staff_member_required
def production_summary_api(request):
    start = request.GET.get("start", "")
    end = request.GET.get("end", "")
    try:
        start_date = dt.strptime(start, "%Y-%m-%d").date()
        end_date = dt.strptime(end, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return JsonResponse({"error": "Invalid date"}, status=400)

    if start_date > end_date:
        start_date, end_date = end_date, start_date

    items = (
        OrderItem.objects
        .filter(
            order__created_at__date__gte=start_date,
            order__created_at__date__lte=end_date,
            order__status__in=PAID_STATUSES,
            product__name__startswith="แป้ง",
        )
        .values("product__name", "order__customer_name")
        .annotate(qty=Sum("quantity"))
        .order_by("product__name", "order__customer_name")
    )

    products = {}
    for row in items:
        pname = row["product__name"]
        if pname not in products:
            products[pname] = {"name": pname, "total_qty": 0, "customers": []}
        products[pname]["total_qty"] += row["qty"]
        products[pname]["customers"].append({
            "name": row["order__customer_name"],
            "qty": row["qty"],
        })

    prod_list = list(products.values())
    grand_total = sum(p["total_qty"] for p in prod_list)

    return JsonResponse({
        "products": prod_list,
        "grand_total": grand_total,
        "start": start,
        "end": end,
    })


@staff_member_required
def production_summary_view(request):
    return render(request, "products/admin/production.html", {
        "section": "production",
    })


@staff_member_required
def production_plan_api(request):
    """แบ่งคิวผลิตเป็นรอบ 11,000g ตามลำดับ Flash → ขนส่งอื่น → รับที่ร้าน"""
    date_str = request.GET.get("date", "").strip()
    try:
        queue_date = dt.strptime(date_str, "%Y-%m-%d").date() if date_str else timezone.localdate()
    except ValueError:
        return JsonResponse({"error": "วันที่ไม่ถูกต้อง"}, status=400)
    return JsonResponse(build_plan(queue_date=queue_date))


@staff_member_required
def export_orders_csv(request):
    status_filter = request.GET.get("status", "")
    q = request.GET.get("q", "")
    orders = Order.objects.all().order_by("-created_at", "-id")
    if status_filter:
        orders = orders.filter(status=status_filter)
    if q:
        orders = orders.filter(
            models.Q(id__icontains=q) |
            models.Q(customer_name__icontains=q) |
            models.Q(customer_phone__icontains=q)
        )
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    from datetime import date
    response["Content-Disposition"] = f"attachment; filename=orders-{date.today().isoformat()}.csv"
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(["Order#", "ชื่อ", "เบอร์โทร", "ที่อยู่", "ยอดรวม", "สถานะ", "วันที่", "เลขแทร็ก", "ขนส่ง"])
    for o in orders:
        writer.writerow([
            f"PX{o.id}", o.customer_name, o.customer_phone,
            o.customer_address, o.total_price, o.get_status_display(),
            o.created_at.strftime("%d/%m/%Y %H:%M"),
            o.tracking_number, o.carrier_label,
        ])
    return response


@staff_member_required
def order_list(request):
    status_filter = request.GET.get("status", "")
    q = request.GET.get("q", "")

    orders = Order.objects.all().order_by("-created_at", "-id")

    if status_filter:
        orders = orders.filter(status=status_filter)
    if q:
        orders = orders.filter(
            models.Q(id__icontains=q) |
            models.Q(customer_name__icontains=q) |
            models.Q(customer_phone__icontains=q)
        )

    paginator = Paginator(orders, 20)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "products/admin/order_list.html", {
        "orders": page,
        "status_filter": status_filter,
        "q": q,
        "order_statuses": Order.STATUS,
        "section": "orders",
    })


@staff_member_required
def order_detail(request, pk):
    order = get_object_or_404(Order, pk=pk)
    return render(request, "products/admin/order_detail.html", {
        "order": order,
        "order_statuses": Order.STATUS,
        "section": "orders",
    })


@staff_member_required
@require_POST
def order_update_status(request, pk):
    order = get_object_or_404(Order, pk=pk)
    new_status = request.POST.get("status", "")

    queue_date_str = request.POST.get("queue_date", "").strip()

    updated_fields = []
    changed = False

    # Handle queue_date change even if status is same
    if queue_date_str:
        from datetime import datetime
        try:
            new_queue = datetime.strptime(queue_date_str, "%Y-%m-%d").date()
            if order.queue_date != new_queue:
                order.queue_date = new_queue
                updated_fields.append("queue_date")
                changed = True
        except ValueError:
            pass

    valid_statuses = [s[0] for s in Order.STATUS]
    if new_status not in valid_statuses:
        if changed:
            order.save(update_fields=updated_fields)
            messages.success(request, f"อัปเดตคิวผลิตเป็น {order.queue_date}")
        else:
            messages.error(request, "สถานะไม่ถูกต้อง")
        return redirect("admin_order_detail", pk=order.pk)

    old_status = order.status
    if old_status == new_status and not changed:
        messages.info(request, "ไม่มีการเปลี่ยนแปลง")
        return redirect("admin_order_detail", pk=order.pk)

    order.status = new_status
    updated_fields.append("status")
    if new_status == "paid" and not order.paid_at:
        order.paid_at = timezone.now()
        updated_fields.append("paid_at")
    if new_status == "shipping":
        tracking = request.POST.get("tracking_number", "").strip()
        carrier = request.POST.get("carrier", "").strip()
        if tracking:
            order.tracking_number = tracking
            updated_fields.append("tracking_number")
        if carrier:
            order.carrier = carrier
            updated_fields.append("carrier")
    order.save(update_fields=updated_fields)

    if old_status != new_status:
        OrderLog.objects.create(
            order=order,
            status_from=old_status,
            status_to=new_status,
            note=f"Admin ({request.user}): {dict(Order.STATUS).get(old_status)} → {dict(Order.STATUS).get(new_status)}",
        )

        try:
            notify_customer_status_change(order, request)
        except Exception as e:
            logger.exception("order_update_status notify failed: %s", e)

    msg = f"ออเดอร์ #PX{order.id}"
    if old_status != new_status:
        msg += f": {dict(Order.STATUS).get(old_status)} → {dict(Order.STATUS).get(new_status)}"
    if "queue_date" in updated_fields:
        msg += f" คิวผลิต: {order.queue_date}"
    messages.success(request, msg)
    return redirect("admin_order_detail", pk=order.pk)


@staff_member_required
@require_POST
def order_delete(request, pk):
    order = get_object_or_404(Order, pk=pk)
    oid = order.id
    order.delete()
    messages.success(request, f"ลบออเดอร์ #PX{oid} แล้ว")
    return redirect("admin_order_list")


@staff_member_required
def product_list(request):
    products = Product.objects.all().order_by("-created_at", "-id")
    return render(request, "products/admin/product_list.html", {
        "products": products,
        "section": "products",
    })


def _parse_product_form(request):
    data = request.POST.dict()
    errors = {}
    cleaned = {}

    name = request.POST.get("name", "").strip()
    if not name:
        errors["name"] = "กรุณากรอกชื่อสินค้า"
    elif len(name) > 200:
        errors["name"] = "ชื่อสินค้าต้องไม่เกิน 200 ตัวอักษร"
    cleaned["name"] = name

    def _decimal(field, label, default=None, max_value=Decimal("99999999.99")):
        raw = (request.POST.get(field) or "").strip()
        if raw == "":
            if default is None:
                errors[field] = f"กรุณากรอก{label}"
                return None
            raw = default
        try:
            value = Decimal(raw)
        except (InvalidOperation, ValueError):
            errors[field] = f"{label}ต้องเป็นตัวเลข"
            return None
        if not value.is_finite() or value < 0:
            errors[field] = f"{label}ต้องเป็นตัวเลขตั้งแต่ 0 ขึ้นไป"
            return None
        if value > max_value:
            errors[field] = f"{label}มีค่าสูงเกินไป"
            return None
        return value.quantize(Decimal("0.01"))

    cleaned["price"] = _decimal("price", "ราคา")
    cleaned["box_price"] = _decimal("box_price", "ค่ากล่อง", default="0", max_value=Decimal("999999.99"))

    raw_min = (request.POST.get("min_order_qty") or "1").strip()
    try:
        min_qty = int(raw_min)
        if min_qty < 1 or min_qty > 999999:
            raise ValueError
        cleaned["min_order_qty"] = min_qty
    except (TypeError, ValueError):
        errors["min_order_qty"] = "จำนวนขั้นต่ำต้องเป็นจำนวนเต็มตั้งแต่ 1 ขึ้นไป"

    raw_size = (request.POST.get("size") or "").strip()
    if raw_size:
        try:
            size = int(raw_size)
            if size < 1 or size > 999:
                raise ValueError
            cleaned["size"] = size
        except (TypeError, ValueError):
            errors["size"] = "ขนาดต้องเป็นจำนวนเต็มตั้งแต่ 1 ขึ้นไป"
    else:
        cleaned["size"] = None

    raw_cat = (request.POST.get("category") or "").strip()
    if raw_cat:
        if raw_cat.isdigit() and Category.objects.filter(pk=int(raw_cat)).exists():
            cleaned["category_id"] = int(raw_cat)
        else:
            errors["category"] = "หมวดหมู่ที่เลือกไม่ถูกต้อง"
            cleaned["category_id"] = None
    else:
        cleaned["category_id"] = None

    cleaned["description"] = request.POST.get("description", "").strip()
    cleaned["is_active"] = request.POST.get("is_active") == "on"
    cleaned["is_featured"] = request.POST.get("is_featured") == "on"
    return data, cleaned, errors


@staff_member_required
def product_create(request):
    form_data = None
    field_errors = None
    if request.method == "POST":
        form_data, cleaned, field_errors = _parse_product_form(request)
        if not field_errors:
            product = Product.objects.create(**cleaned)
            if request.FILES.get("image"):
                product.image = request.FILES["image"]
                product.save()
            messages.success(request, f"เพิ่มสินค้า '{cleaned['name']}' แล้ว")
            return redirect("admin_product_list")

    categories = Category.objects.all()
    return render(request, "products/admin/product_form.html", {
        "product": None,
        "categories": categories,
        "section": "products",
        "form_data": form_data,
        "field_errors": field_errors,
    })


@staff_member_required
def product_edit(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form_data = None
    field_errors = None

    if request.method == "POST":
        form_data, cleaned, field_errors = _parse_product_form(request)
        if not field_errors:
            for field, value in cleaned.items():
                setattr(product, field, value)
            if request.FILES.get("image"):
                product.image = request.FILES["image"]
            elif request.POST.get("clear_image"):
                product.image = None
            product.save()
            messages.success(request, f"อัปเดตสินค้า '{product.name}' แล้ว")
            return redirect("admin_product_list")

    categories = Category.objects.all()
    return render(request, "products/admin/product_form.html", {
        "product": product,
        "categories": categories,
        "section": "products",
        "form_data": form_data,
        "field_errors": field_errors,
    })


@staff_member_required
@require_POST
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    name = product.name
    product.delete()
    messages.success(request, f"ลบสินค้า '{name}' แล้ว")
    return redirect("admin_product_list")


@staff_member_required
def category_list(request):
    categories = Category.objects.all()
    return render(request, "products/admin/category_list.html", {
        "categories": categories,
        "section": "categories",
    })


def _parse_category_form(request):
    data = request.POST.dict()
    name = request.POST.get("name", "").strip()
    icon = request.POST.get("icon", "").strip()[:10] or "📂"
    raw_order = (request.POST.get("order") or "0").strip()
    errors = {}
    if not name:
        errors["name"] = "กรุณากรอกชื่อหมวดหมู่"
    elif len(name) > 100:
        errors["name"] = "ชื่อหมวดหมู่ต้องไม่เกิน 100 ตัวอักษร"
    try:
        order = int(raw_order)
        if order < 0:
            raise ValueError
    except (TypeError, ValueError):
        order = 0
        errors["order"] = "ลำดับต้องเป็นจำนวนเต็มตั้งแต่ 0 ขึ้นไป"
    data.update({"name": name, "icon": icon, "order": raw_order})
    return data, name, icon, order, errors


@staff_member_required
def category_create(request):
    form_data = None
    field_errors = None
    if request.method == "POST":
        form_data, name, icon, order, field_errors = _parse_category_form(request)
        if not field_errors:
            Category.objects.create(name=name, icon=icon, order=order)
            messages.success(request, f"เพิ่มหมวดหมู่ '{name}' แล้ว")
            return redirect("admin_category_list")
    return render(request, "products/admin/category_form.html", {
        "category": None,
        "section": "categories",
        "form_data": form_data,
        "field_errors": field_errors,
    })


@staff_member_required
def category_edit(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    form_data = None
    field_errors = None
    if request.method == "POST":
        form_data, name, icon, order, field_errors = _parse_category_form(request)
        if not field_errors:
            cat.name = name
            cat.icon = icon
            cat.order = order
            cat.save()
            messages.success(request, f"อัปเดตหมวดหมู่ '{cat.name}' แล้ว")
            return redirect("admin_category_list")
    return render(request, "products/admin/category_form.html", {
        "category": cat,
        "section": "categories",
        "form_data": form_data,
        "field_errors": field_errors,
    })


@staff_member_required
@require_POST
def category_delete(request, pk):
    cat = get_object_or_404(Category, pk=pk)
    name = cat.name
    cat.delete()
    messages.success(request, f"ลบหมวดหมู่ '{name}' แล้ว")
    return redirect("admin_category_list")


@staff_member_required
def user_list(request):
    q = request.GET.get("q", "")
    users = User.objects.all().order_by("-date_joined")

    if q:
        users = users.filter(
            models.Q(username__icontains=q) |
            models.Q(email__icontains=q) |
            models.Q(first_name__icontains=q) |
            models.Q(last_name__icontains=q)
        )

    users = users.annotate(order_count=Count("orders"))

    paginator = Paginator(users, 20)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "products/admin/user_list.html", {
        "users": page,
        "q": q,
        "section": "users",
    })


@staff_member_required
def user_detail(request, pk):
    user = get_object_or_404(User, pk=pk)
    profile = getattr(user, "profile", None)
    addresses = user.addresses.all()
    orders = user.orders.all().order_by("-created_at", "-id")
    can_edit_cost = user.has_perm("products.can_edit_cost_assumptions")
    superuser_count = User.objects.filter(is_superuser=True, is_active=True).count()
    return render(request, "products/admin/user_detail.html", {
        "profile_user": user,
        "profile": profile,
        "addresses": addresses,
        "orders": orders,
        "can_edit_cost": can_edit_cost,
        "superuser_count": superuser_count,
        "section": "users",
    })


@admin_required
@require_POST
def user_toggle_active(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user:
        messages.error(request, "ไม่สามารถปิดใช้งานบัญชีตัวเองได้")
        return redirect("admin_user_list")
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    status = "เปิดใช้งาน" if user.is_active else "ปิดใช้งาน"
    messages.success(request, f"{status} {user.username} แล้ว")
    return redirect("admin_user_list")


@admin_required
@require_POST
def user_update_role(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, "ไม่สามารถแก้สิทธิ์บัญชีตัวเองได้")
        return redirect("admin_user_detail", pk=pk)

    make_staff = request.POST.get("is_staff") == "on"
    make_superuser = request.POST.get("is_superuser") == "on"
    can_edit_cost = request.POST.get("can_edit_cost_assumptions") == "on"

    # เจ้าของร้าน (superuser) เท่านั้นที่แต่งตั้ง/ถอด superuser ได้
    if make_superuser and not request.user.is_superuser:
        messages.error(request, "เฉพาะเจ้าของร้านเท่านั้นที่แต่งตั้งเจ้าของร้านคนอื่นได้")
        return redirect("admin_user_detail", pk=pk)

    # ห้ามถอด superuser คนสุดท้าย
    if target.is_superuser and not make_superuser:
        other_superusers = User.objects.filter(is_superuser=True, is_active=True).exclude(pk=target.pk).count()
        if other_superusers == 0:
            messages.error(request, "ไม่สามารถถอดสิทธิ์เจ้าของร้านคนสุดท้ายได้")
            return redirect("admin_user_detail", pk=pk)

    # superuser ควรมี staff ด้วยเสมอ
    if make_superuser:
        make_staff = True

    target.is_staff = make_staff
    target.is_superuser = make_superuser
    target.save(update_fields=["is_staff", "is_superuser"])

    # สิทธิ์แก้ต้นทุน (เฉพาะกรณีที่มี permission นี้ในระบบ)
    try:
        perm = Permission.objects.get(codename="can_edit_cost_assumptions")
        if can_edit_cost:
            target.user_permissions.add(perm)
        else:
            target.user_permissions.remove(perm)
    except Permission.DoesNotExist:
        pass

    role_parts = []
    if target.is_superuser:
        role_parts.append("เจ้าของร้าน")
    elif target.is_staff:
        role_parts.append("แอดมิน")
    else:
        role_parts.append("ลูกค้าทั่วไป")
    if can_edit_cost:
        role_parts.append("แก้ต้นทุนได้")
    messages.success(request, f"อัปเดตสิทธิ์ {target.username} เป็น: {', '.join(role_parts)}")
    return redirect("admin_user_detail", pk=pk)


@admin_required
@require_POST
def user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target == request.user:
        messages.error(request, "ไม่สามารถลบบัญชีตัวเองได้")
        return redirect("admin_user_list")
    name = target.username
    target.delete()
    messages.success(request, f"ลบสมาชิก '{name}' แล้ว")
    return redirect("admin_user_list")


# ==================== COST / PROFIT ASSUMPTIONS (ADMIN ONLY) ====================


@cost_editor_required
def cost_assumptions(request):
    """แก้ไขชื่อวัตถุดิบ/ราคา/ค่าสมมติ แล้วให้ระบบคำนวณต้นทุน–กำไรใหม่ทันที

    ⚠️ ข้อมูลทั้งหมดเป็นค่าสมมติที่ทีมกำหนดเอง ไม่ใช่ข้อมูลจากร้านจริง
    เฉพาะ staff ที่มีสิทธิ์ can_edit_cost_assumptions เท่านั้น
    (ไม่มีในหน้าร้าน/API สาธารณะ) และทุกการแก้ถูกบันทึกประวัติไว้
    """
    ingredients = list(AssumedIngredient.objects.all())
    setting_rows = {r.key: r for r in AssumedCostSetting.objects.all()}
    settings = load_cost_settings()
    cost_per_gram = dough_cost_per_gram()
    ratio_sum = sum(
        (Decimal(i.ratio_percent) for i in ingredients if i.is_active), ZERO
    )

    if request.method == "POST":
        action = request.POST.get("action", "")

        if action.startswith("delete_ingredient:"):
            pk = action.split(":", 1)[1]
            row = AssumedIngredient.objects.filter(pk=pk).first()
            if row:
                log_cost_change(
                    request, "delete", "ingredient", row.name,
                    old=f"{row.price_per_kg} ฿/กก., {row.ratio_percent}%",
                )
                row.delete()
                messages.success(request, "ลบวัตถุดิบสมมติแล้ว")
            return redirect("admin_cost_assumptions")

        if action == "reset_defaults":
            n_ing = AssumedIngredient.objects.count()
            n_set = AssumedCostSetting.objects.count()
            seed_defaults()
            log_cost_change(
                request, "reset", "all", "ค่าสมมติทั้งหมด",
                note=f"คืนค่าตั้งต้น (เดิม {n_ing} วัตถุดิบ / {n_set} การตั้งค่า)",
            )
            messages.success(request, "คืนค่าตั้งต้นทั้งหมดแล้ว (ยังเป็นข้อมูลสมมติ)")
            return redirect("admin_cost_assumptions")

        if action == "save_all":
            errors = []
            seen = set()

            # บันทึกไว้ในประวัติด้วยว่ากดเซฟทั้งที่สัดส่วนไม่ครบ 100%
            posted_ratio_sum = ZERO
            for row in ingredients:
                try:
                    posted_ratio_sum += Decimal(request.POST.get(f"ratio_{row.pk}") or "0")
                except (InvalidOperation, ValueError):
                    pass
            if (request.POST.get("new_name") or "").strip():
                try:
                    posted_ratio_sum += Decimal(request.POST.get("new_ratio") or "0")
                except (InvalidOperation, ValueError):
                    pass
            ratio_note = (
                f"บันทึกทั้งที่สัดส่วนรวม {posted_ratio_sum}% (ไม่ใช่ 100%)"
                if posted_ratio_sum != Decimal("100") else ""
            )

            def as_decimal(raw, field):
                try:
                    value = Decimal(raw or "0")
                except (InvalidOperation, ValueError):
                    errors.append(f"{field}: กรอกเป็นตัวเลขเท่านั้น")
                    return None
                if value < 0:
                    errors.append(f"{field}: ห้ามติดลบ")
                    return None
                return value

            for row in ingredients:
                name = (request.POST.get(f"name_{row.pk}") or "").strip()
                price = as_decimal(request.POST.get(f"price_{row.pk}"), f"ราคา {name or row.name}")
                ratio = as_decimal(request.POST.get(f"ratio_{row.pk}"), f"สัดส่วน {name or row.name}")
                if not name:
                    errors.append("ชื่อวัตถุดิบห้ามว่าง")
                    continue
                if name in seen:
                    errors.append(f"ชื่อวัตถุดิบซ้ำ: {name}")
                    continue
                if price is None or ratio is None:
                    continue
                seen.add(name)
                active = f"active_{row.pk}" in request.POST
                changes = []
                if row.name != name:
                    changes.append(("name", row.name, name))
                if row.price_per_kg != price:
                    changes.append(("price_per_kg", row.price_per_kg, price))
                if row.ratio_percent != ratio:
                    changes.append(("ratio_percent", row.ratio_percent, ratio))
                if row.is_active != active:
                    changes.append(("is_active", row.is_active, active))
                row.name = name
                row.price_per_kg = price
                row.ratio_percent = ratio
                row.is_active = active
                row.save()
                for field, old, new in changes:
                    log_cost_change(
                        request, "update", "ingredient", name,
                        field=field, old=old, new=new, note=ratio_note,
                    )

            new_name = (request.POST.get("new_name") or "").strip()
            if new_name:
                if new_name in seen:
                    errors.append(f"ชื่อวัตถุดิบซ้ำ: {new_name}")
                else:
                    price = as_decimal(request.POST.get("new_price"), f"ราคา {new_name}")
                    ratio = as_decimal(request.POST.get("new_ratio"), f"สัดส่วน {new_name}")
                    if price is not None and ratio is not None:
                        AssumedIngredient.objects.create(
                            name=new_name, price_per_kg=price,
                            ratio_percent=ratio, is_active=True,
                        )
                        log_cost_change(
                            request, "create", "ingredient", new_name,
                            new=f"{price} ฿/กก., {ratio}%", note=ratio_note,
                        )

            for key, (label, default) in SETTING_DEFAULTS.items():
                raw = request.POST.get(f"setting_{key}")
                if raw in (None, ""):
                    continue
                value = as_decimal(raw, label)
                if value is None:
                    continue
                row = setting_rows.get(key)
                if row is None:
                    AssumedCostSetting.objects.create(key=key, label=label, value=value)
                    log_cost_change(request, "setting", "setting", label, field=key, new=value)
                elif row.value != value:
                    old_value = row.value
                    row.value = value
                    row.save()
                    log_cost_change(
                        request, "setting", "setting", label,
                        field=key, old=old_value, new=value,
                    )

            if errors:
                for error in errors[:5]:
                    messages.error(request, error)
            else:
                messages.success(request, "บันทึกค่าสมมติแล้ว — ระบบคำนวณต้นทุน–กำไรใหม่ทันที")
            return redirect("admin_cost_assumptions")

    all_settings = [
        {
            "key": key,
            "label": SETTING_DEFAULTS[key][0],
            "value": settings.get(key),
        }
        for key in SETTING_DEFAULTS
    ]
    products = Product.objects.filter(is_active=True).order_by("size", "name")
    previews = [
        (
            product,
            estimate_product(product, with_box=True, settings=settings, dough_per_gram=cost_per_gram),
        )
        for product in products
    ]
    return render(request, "products/admin/cost_assumptions.html", {
        "ingredients": ingredients,
        "box_settings": [r for r in all_settings if r["key"].startswith("box_")],
        "label_settings": [r for r in all_settings if r["key"] == "label_per_piece"],
        "shipping_settings": [r for r in all_settings if r["key"].startswith("shipping_")],
        "previews": previews,
        "ratio_sum": ratio_sum,
        "dough_per_gram": cost_per_gram,
        "disclaimer": DATA_DISCLAIMER,
        "admin_only_note": ADMIN_ONLY_NOTE,
        "audits": CostAssumptionAudit.objects.select_related("changed_by")[:30],
        "section": "cost",
    })


# ==================== FORECAST ====================


@staff_member_required
def forecast_dashboard(request):
    days_ahead = int(request.GET.get("days", 7))
    history_days = int(request.GET.get("history", 90))

    forecast = get_all_forecasts(days_ahead=days_ahead, history_days=history_days)
    historical = get_historical_data(days=history_days)

    # Top products historical chart data
    product_charts = []
    for fp in forecast["products"][:5]:
        prod = fp["product"]
        hist = get_historical_data(product=prod, days=history_days)
        product_charts.append({
            "product": prod,
            "historical": hist,
            "forecast": fp["forecast"],
            "avg_daily": fp["avg_daily"],
        })

    return render(request, "products/admin/forecast.html", {
        "forecast": forecast,
        "historical": historical,
        "product_charts": product_charts,
        "days_ahead": days_ahead,
        "history_days": history_days,
        "section": "forecast",
    })


@staff_member_required
@require_POST
def review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk)
    product_name = review.product.name
    review.delete()
    messages.success(request, f"ลบรีวิวสินค้า '{product_name}' แล้ว")
    return redirect("admin_review_analysis")



