from django.db.models import Count
from .models import Product, OrderItem


def get_recommendations(product, limit=6):
    """
    Find products frequently bought together with this product.
    Uses collaborative filtering: finds orders containing this product,
    then finds other products in those orders ranked by frequency.
    Falls back to random popular products if no order history.
    """
    order_ids = (
        OrderItem.objects.filter(product=product)
        .values_list("order_id", flat=True)
        .distinct()
    )

    if not order_ids:
        return Product.objects.filter(is_active=True).exclude(pk=product.pk)[:limit]

    product_ids = (
        OrderItem.objects.filter(order_id__in=order_ids)
        .exclude(product=product)
        .values("product_id")
        .annotate(count=Count("product_id"))
        .order_by("-count")
        .values_list("product_id", flat=True)[:limit]
    )

    results = list(Product.objects.filter(id__in=product_ids, is_active=True))

    if len(results) < limit:
        existing_ids = [p.id for p in results] + [product.id]
        fill = Product.objects.filter(is_active=True).exclude(id__in=existing_ids)[
            : limit - len(results)
        ]
        results.extend(fill)

    return results


def get_popular_products(limit=10):
    """Most frequently ordered products; falls back to all active products."""
    popular = (
        Product.objects.filter(
            is_active=True,
            orderitem__isnull=False,
        )
        .annotate(order_count=Count("orderitem"))
        .order_by("-order_count")[:limit]
    )
    if popular:
        return popular
    return Product.objects.filter(is_active=True)[:limit]
