from django.conf import settings
from django.db.models import Sum

from .utils import get_cart
from .models import CartItem, Product


def cart_count(request):
    cart = get_cart(request)

    count = (
        CartItem.objects.filter(cart=cart)
        .aggregate(total=Sum("quantity"))["total"] or 0
    )

    return {
        "cart_count": count
    }


def product_map(request):
    products = Product.objects.filter(is_active=True).values("id", "name")
    mapping = {p["name"]: p["id"] for p in products}
    return {
        # dict (ไม่ใช่ JSON string) เพื่อให้ template ใช้ |json_script ได้ —
        # ปลอดภัยกว่า |safe เมื่อชื่อสินค้ามีอักขระอย่าง </script>
        "product_map": mapping
    }


def shop_info(request):
    """ข้อมูลร้านจาก settings/.env — ใช้ร่วมกันทุกหน้า กันข้อมูลคลาดเคลื่อน"""
    return {
        "shop_name": settings.SHOP_NAME,
        "shop_name_th": settings.SHOP_NAME_TH,
        "shop_address": settings.SHOP_ADDRESS,
        "shop_map_url": settings.SHOP_MAPS_URL,
        "shop_maps_url": settings.SHOP_MAPS_URL,  # alias กัน template เก่ายังใช้ชื่อเดิม
        "shop_phone": settings.SHOP_PHONE,
        "shop_owner_contact": settings.SHOP_OWNER_CONTACT,
        "shop_hours": settings.SHOP_HOURS,
        "shop_pickup_hours": settings.SHOP_PICKUP_HOURS,
    }