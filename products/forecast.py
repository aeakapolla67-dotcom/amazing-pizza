import logging
from collections import defaultdict
from datetime import timedelta, date

from django.db.models import Sum
from django.utils import timezone

from .models import Order, OrderItem, Product

logger = logging.getLogger(__name__)

PAID_STATUSES = ["paid", "shipping", "completed"]


def _get_daily_sales(days=90):
    today = timezone.localdate()
    start = today - timedelta(days=days)
    qs = (
        OrderItem.objects
        .filter(
            order__created_at__date__gte=start,
            order__status__in=PAID_STATUSES,
        )
        .values("product_id", "order__created_at__date")
        .annotate(total_qty=Sum("quantity"))
        .order_by("order__created_at__date")
    )
    daily = defaultdict(lambda: defaultdict(int))
    for row in qs:
        pid = row["product_id"]
        d = row["order__created_at__date"]
        daily[pid][d] += row["total_qty"]
    return daily


def _moving_average(data, window=7):
    if len(data) < window:
        return sum(data) / max(len(data), 1)
    return sum(data[-window:]) / window


def _exponential_smoothing(data, alpha=0.3):
    if not data:
        return 0
    result = data[0]
    for val in data[1:]:
        result = alpha * val + (1 - alpha) * result
    return result


def forecast_product(pid, daily, days=7, window=7):
    sales_by_date = daily.get(pid, {})
    if not sales_by_date:
        return {"forecast": [0] * days, "avg_daily": 0, "total_forecast": 0}

    today = timezone.localdate()
    sorted_dates = sorted(sales_by_date.keys())
    values = [sales_by_date[d] for d in sorted_dates]

    if len(values) < 3:
        avg = sum(values) / len(values)
        return {"forecast": [round(avg)] * days, "avg_daily": round(avg, 1), "total_forecast": round(avg * days)}

    ma = _moving_average(values, min(window, len(values)))
    es = _exponential_smoothing(values)
    blended = (ma * 0.4 + es * 0.6)

    recent_trend = 1.0
    recent_7 = values[-7:] if len(values) >= 7 else values
    older_7 = values[-14:-7] if len(values) >= 14 else values[:max(len(values)-7, 1)]
    if older_7 and sum(older_7) > 0:
        trend_ratio = sum(recent_7) / sum(older_7)
        if trend_ratio > 1.5:
            recent_trend = 1.15
        elif trend_ratio < 0.5:
            recent_trend = 0.85

    forecast_values = []
    for i in range(days):
        base = blended * recent_trend
        day_of_week = (today + timedelta(days=i)).weekday()
        weekday_factor = _day_of_week_factor(daily, pid, day_of_week)
        forecast_values.append(max(0, round(base * weekday_factor)))

    total = sum(forecast_values)
    avg_daily = round(total / days, 1)

    return {
        "forecast": forecast_values,
        "avg_daily": avg_daily,
        "total_forecast": total,
        "blended": round(blended, 1),
        "trend": round(recent_trend, 2),
    }


def _day_of_week_factor(daily, pid, target_weekday):
    sales_by_date = daily.get(pid, {})
    if not sales_by_date:
        return 1.0
    weekday_totals = defaultdict(list)
    for d, qty in sales_by_date.items():
        weekday_totals[d.weekday()].append(qty)
    if target_weekday not in weekday_totals or not weekday_totals[target_weekday]:
        return 1.0
    all_values = [v for vals in weekday_totals.values() for v in vals]
    if not all_values:
        return 1.0
    avg_all = sum(all_values) / len(all_values)
    avg_target = sum(weekday_totals[target_weekday]) / len(weekday_totals[target_weekday])
    if avg_all == 0:
        return 1.0
    return avg_target / avg_all


def get_all_forecasts(days_ahead=7, history_days=90):
    daily = _get_daily_sales(history_days)
    products = Product.objects.filter(is_active=True)
    results = []
    total_forecast_revenue = 0

    for p in products:
        fc = forecast_product(p.id, daily, days=days_ahead)
        if fc["total_forecast"] == 0:
            continue
        results.append({
            "product": p,
            "forecast": fc["forecast"],
            "avg_daily": fc["avg_daily"],
            "total_forecast": fc["total_forecast"],
            "revenue_forecast": round(fc["total_forecast"] * float(p.price), 2),
        })
        total_forecast_revenue += results[-1]["revenue_forecast"]

    results.sort(key=lambda x: -x["total_forecast"])
    return {
        "products": results,
        "total_forecast_revenue": round(total_forecast_revenue, 2),
        "total_forecast_orders": sum(r["total_forecast"] for r in results),
        "days_ahead": days_ahead,
        "forecast_date": timezone.localdate(),
    }


def get_historical_data(product=None, days=90):
    today = timezone.localdate()
    start = today - timedelta(days=days)

    qs = (
        OrderItem.objects
        .filter(
            order__created_at__date__gte=start,
            order__status__in=PAID_STATUSES,
        )
    )
    if product:
        qs = qs.filter(product=product)

    qs = qs.values("order__created_at__date").annotate(
        total_qty=Sum("quantity"),
        total_revenue=Sum("price"),
    ).order_by("order__created_at__date")

    labels = []
    quantities = []
    revenues = []
    current = start
    data_map = {}
    for row in qs:
        data_map[row["order__created_at__date"]] = {
            "qty": row["total_qty"],
            "rev": row["total_revenue"],
        }

    while current <= today:
        labels.append(current.strftime("%d/%m"))
        d = data_map.get(current, {"qty": 0, "rev": 0})
        quantities.append(d["qty"])
        revenues.append(float(d["rev"]))
        current += timedelta(days=1)

    return {"labels": labels, "quantities": quantities, "revenues": revenues}



