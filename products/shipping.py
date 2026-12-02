from dataclasses import dataclass
from decimal import Decimal


# ค่าส่งคิดตามจำนวนถาด/แผ่น (ไม่ใช่ราคาสินค้าและไม่แยกโซนจังหวัด)
SHIPPING_TIERS = (
    (1, 10, Decimal("75.00")),
    (11, 29, Decimal("95.00")),
    (30, 49, Decimal("120.00")),
)
FREE_SHIPPING_MIN_TRAYS = 50

# ชื่อเดิมที่โค้ด/เทสต์เก่าอ้างถึง — ตอนนี้ความหมายคือ "จำนวนถาดขั้นต่ำที่ส่งฟรี"
FREE_SHIPPING_THRESHOLD = FREE_SHIPPING_MIN_TRAYS


@dataclass
class ShippingResult:
    fee: Decimal
    free_shipping: bool
    quantity: int


def calculate_shipping(total_quantity, province: str = "") -> ShippingResult:
    """ค่าส่งตามจำนวนถาดรวมทั้งออเดอร์

    province ยังรับไว้เพื่อความเข้ากันได้กับ caller เดิม แต่ไม่มีผลต่อค่าส่งแล้ว
    (ร้านใช้เรตเดียวทุกพื้นที่ ลูกค้าจ่ายตามน้ำหนัก/จำนวนถาดจริง)
    """
    try:
        qty = int(total_quantity or 0)
    except (TypeError, ValueError):
        qty = 0

    if qty <= 0:
        return ShippingResult(Decimal("0.00"), False, 0)
    if qty >= FREE_SHIPPING_MIN_TRAYS:
        return ShippingResult(Decimal("0.00"), True, qty)

    for low, high, fee in SHIPPING_TIERS:
        if low <= qty <= high:
            return ShippingResult(fee, False, qty)

    return ShippingResult(Decimal("0.00"), False, qty)
