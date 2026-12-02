"""ต้นทุน–กำไรขั้นต้นแบบ **ค่าสมมติ** (แอดมินแก้ไขข้อมูลได้)

⚠️ ประกาศสำคัญ (ห้ามลบ)
-------------------------------------------------------------------------
ราคาวัตถุดิบ สัดส่วนสูตร ต้นทุนบรรจุภัณฑ์ และค่าขนส่งจริงที่ใช้คำนวณ
เป็น **ค่าที่ทีมพัฒนากำหนดขึ้นเองเพื่อการคำนวณในโปรเจกต์** ไม่ใช่ข้อมูลที่ได้รับ
จากร้านค้าจริง และ **ไม่สะท้อนต้นทุนที่แท้จริงของร้าน** ห้ามนำไปอ้างว่าเป็น
ต้นทุน/กำไรของร้าน หรือเปิดเผยว่าเป็นข้อมูลจากเจ้าของร้าน

แอดมินสามารถ **เพิ่ม/แก้/ลบชื่อวัตถุดิบ ราคาต่อกก. สัดส่วนสูตร ค่ากล่อง/ถุง
และค่าขนส่ง** ได้ที่ ``/admin-dashboard/cost-assumptions/`` → ระบบคำนวณใหม่ทันที
ข้อมูลเหล่านี้เก็บใน ``AssumedIngredient`` / ``AssumedCostSetting`` ซึ่งแยกจาก
ตาราง ``Ingredient`` / ``ProductIngredient`` เดิมของร้านจริง

ข้อมูลที่เป็นของร้านจริง (มีอยู่แล้วในระบบ) มีเพียง:
  - ราคาขายสินค้า (``Product.price``) และค่ากล่องที่เรียกเก็บ (``Product.box_price``)
  - น้ำหนักแป้งต่อแผ่น (``products.production_plan`` — เฉพาะฝั่งแอดมิน)
ผลคำนวณแสดง **เฉพาะหน้าแอดมินเท่านั้น** (ไม่โชว์หน้าร้าน/ลูกค้า)
-------------------------------------------------------------------------
"""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from .production_plan import DOUGH_GRAMS_BY_SIZE, SQUARE_GRAMS, SQUARE_LONG_GRAMS

DATA_DISCLAIMER = (
    "⚠️ ราคาวัตถุดิบ / บรรจุภัณฑ์ / ค่าขนส่งที่ใช้คำนวณเป็นค่าสมมติที่ทีมพัฒนากำหนดเอง "
    "ไม่ใช่ข้อมูลจากร้านจริง และไม่สะท้อนต้นทุนที่แท้จริงของร้าน"
)
ADMIN_ONLY_NOTE = (
    "ผลการคำนวณหาต้นทุน–หักกำไรแสดงเฉพาะหน้าแอดมินเท่านั้น "
    "(ไม่แสดงบนหน้าร้าน/ลูกค้า)"
)

ZERO = Decimal("0")
HUNDRED = Decimal("100")
THOUSAND = Decimal("1000")


def money(value) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ── 1) ค่าตั้งต้น (ใช้เมื่อยังไม่มีข้อมูลใน DB / ปุ่ม "คืนค่าตั้งต้น") ────────────
# ⚠️ ทั้งหมดเป็นค่าสมมติที่ทีมกำหนดเอง — แอดมินแก้ได้จากหน้าเว็บ
INGREDIENT_COST_PER_KG = {
    "แป้งสาลี": Decimal("25.00"),
    "น้ำ": Decimal("0.10"),
    "เชื้อราอินสตันต์": Decimal("400.00"),
    "เกลือ": Decimal("20.00"),
    "น้ำตาล": Decimal("35.00"),
    "น้ำมันพืช": Decimal("120.00"),
}

RECIPE_RATIO = {
    "แป้งสาลี": Decimal("60"),
    "น้ำ": Decimal("32"),
    "เชื้อราอินสตันต์": Decimal("1"),
    "เกลือ": Decimal("1.5"),
    "น้ำตาล": Decimal("2"),
    "น้ำมันพืช": Decimal("3.5"),
}

DOUGH_COST_PER_GRAM = sum(
    (ratio / HUNDRED) * (INGREDIENT_COST_PER_KG[name] / THOUSAND)
    for name, ratio in RECIPE_RATIO.items()
)

BOX_COST_BY_SIZE = {
    3: Decimal("0.60"), 5: Decimal("1.50"), 6: Decimal("1.50"), 7: Decimal("2.20"),
    8: Decimal("5.00"), 9: Decimal("3.80"), 10: Decimal("3.80"), 12: Decimal("11.00"),
}
SQUARE_BOX_COST = Decimal("3.80")
SQUARE_LONG_BOX_COST = Decimal("3.00")
MINI_SET_BOX_COST = Decimal("2.00")
LABEL_COST_PER_PIECE = Decimal("0.50")  # ถุง/สติกเกอร์/ฉลากต่อแผ่น

SHIPPING_COST_TIERS = (
    (10, Decimal("60.00")),
    (29, Decimal("80.00")),
    (49, Decimal("100.00")),
    (None, Decimal("130.00")),  # ≥50 ถาด: ร้านส่งฟรีจึงแบกต้นทุนเอง
)

# key → (ป้ายชื่อในหน้าแอดมิน, ค่าตั้งต้น)
SETTING_DEFAULTS = {
    "box_3": ('กล่อง 3" (บาท/แผ่น)', BOX_COST_BY_SIZE[3]),
    "box_5": ('กล่อง 5" (บาท/แผ่น)', BOX_COST_BY_SIZE[5]),
    "box_6": ('กล่อง 6" (บาท/แผ่น)', BOX_COST_BY_SIZE[6]),
    "box_7": ('กล่อง 7" (บาท/แผ่น)', BOX_COST_BY_SIZE[7]),
    "box_8": ('กล่อง 8" (บาท/แผ่น)', BOX_COST_BY_SIZE[8]),
    "box_9": ('กล่อง 9" (บาท/แผ่น)', BOX_COST_BY_SIZE[9]),
    "box_10": ('กล่อง 10" (บาท/แผ่น)', BOX_COST_BY_SIZE[10]),
    "box_12": ('กล่อง 12" (บาท/แผ่น)', BOX_COST_BY_SIZE[12]),
    "box_square": ("กล่องสี่เหลี่ยม 9×9 (บาท/แผ่น)", SQUARE_BOX_COST),
    "box_square_long": ("กล่องสี่เหลี่ยมยาว (บาท/แผ่น)", SQUARE_LONG_BOX_COST),
    "box_mini_set": ("กล่องเซ็ตมินิ (บาท/แผ่น)", MINI_SET_BOX_COST),
    "label_per_piece": ("ถุง/สติกเกอร์/ฉลาก (บาท/แผ่น)", LABEL_COST_PER_PIECE),
    "shipping_tier1_max": ("ค่าส่งขั้น 1 สูงสุด (ถาด)", Decimal(str(SHIPPING_COST_TIERS[0][0]))),
    "shipping_tier1_cost": ("ค่าส่งขั้น 1 ต้นทุน (บาท)", SHIPPING_COST_TIERS[0][1]),
    "shipping_tier2_max": ("ค่าส่งขั้น 2 สูงสุด (ถาด)", Decimal(str(SHIPPING_COST_TIERS[1][0]))),
    "shipping_tier2_cost": ("ค่าส่งขั้น 2 ต้นทุน (บาท)", SHIPPING_COST_TIERS[1][1]),
    "shipping_tier3_max": ("ค่าส่งขั้น 3 สูงสุด (ถาด)", Decimal(str(SHIPPING_COST_TIERS[2][0]))),
    "shipping_tier3_cost": ("ค่าส่งขั้น 3 ต้นทุน (บาท)", SHIPPING_COST_TIERS[2][1]),
    "shipping_over_cost": ("ค่าส่ง ≥ขั้นสุดท้าย (บาท)", SHIPPING_COST_TIERS[3][1]),
}


# ── 2) อ่านค่าที่แอดมินแก้จาก DB (fallback = ค่าตั้งต้นด้านบน) ────────────────
def _rows(model_name):
    """กันกรณีเรียกก่อน migrate / จากสคริปต์ที่ยังไม่ setup apps"""
    from django.core.exceptions import AppRegistryNotReady
    from django.db import DatabaseError

    try:
        from . import models
        return list(getattr(models, model_name).objects.all())
    except (AppRegistryNotReady, DatabaseError, AttributeError):
        return []


def ingredient_inputs():
    """คืน (ราคาต่อกก., สัดส่วน%) จากสิ่งที่แอดมินใส่"""
    rows = [r for r in _rows("AssumedIngredient") if r.is_active]
    if not rows:
        return dict(INGREDIENT_COST_PER_KG), dict(RECIPE_RATIO)
    return (
        {r.name: Decimal(r.price_per_kg) for r in rows},
        {r.name: Decimal(r.ratio_percent) for r in rows},
    )


def dough_cost_per_gram() -> Decimal:
    """ต้นทุนแป้ง 1 กรัม — คำนวณจากราคา/สัดส่วนที่แอดมินกำหนด"""
    costs, ratios = ingredient_inputs()
    return sum(
        (ratios.get(name, ZERO) / HUNDRED) * (costs.get(name, ZERO) / THOUSAND)
        for name in set(costs) | set(ratios)
    )


def load_cost_settings() -> dict:
    """คืน dict ของค่าสมมติอื่น ๆ (กล่อง/ถุง/ค่าส่ง) ที่แอดมินแก้ได้"""
    values = {r.key: Decimal(r.value) for r in _rows("AssumedCostSetting")}
    for key, (label, default) in SETTING_DEFAULTS.items():
        values.setdefault(key, Decimal(default))
    return values


def setting_value(settings: dict, key: str) -> Decimal:
    return Decimal(settings.get(key, SETTING_DEFAULTS[key][1]))


def seed_defaults():
    """สร้าง/คืนค่าตั้งต้นลงตารางที่แอดมินแก้ได้ (ใช้ปุ่ม "คืนค่าตั้งต้น")"""
    from django.db import transaction

    from .models import AssumedCostSetting, AssumedIngredient

    with transaction.atomic():
        AssumedIngredient.objects.all().delete()
        AssumedCostSetting.objects.all().delete()
        AssumedIngredient.objects.bulk_create([
            AssumedIngredient(
                name=name,
                price_per_kg=price,
                ratio_percent=RECIPE_RATIO.get(name, ZERO),
                is_active=True,
            )
            for name, price in INGREDIENT_COST_PER_KG.items()
        ])
        AssumedCostSetting.objects.bulk_create([
            AssumedCostSetting(key=key, label=label, value=value)
            for key, (label, value) in SETTING_DEFAULTS.items()
        ])


# ── 3) คำนวณ ──────────────────────────────────────────────────────────────
def grams_for_product(product) -> int | None:
    """น้ำหนักแป้งต่อแผ่น (ก.) — ใช้ข้อมูลจากร้านที่มีอยู่แล้วใน production_plan"""
    name = (getattr(product, "name", "") or "")
    if "สี่เหลี่ยมยาว" in name:
        return SQUARE_LONG_GRAMS
    if "สี่เหลี่ยม" in name:
        return SQUARE_GRAMS
    if "มินิ" in name and ("เซ็ต" in name or "เซต" in name):
        return 40  # สมมติ: เซ็ตมินิ = 1 แผ่น 3 นิ้ว
    return DOUGH_GRAMS_BY_SIZE.get(getattr(product, "size", None))


def box_cost_for_product(product, with_box: bool = False, settings: dict | None = None) -> Decimal:
    """ต้นทุนกล่อง (สมมติ) — ถ้า box_price=0 แปลว่ารวมกล่องในราคาขายอยู่แล้ว"""
    settings = settings if settings is not None else load_cost_settings()
    name = (getattr(product, "name", "") or "")
    if "สี่เหลี่ยมยาว" in name:
        base = setting_value(settings, "box_square_long")
    elif "สี่เหลี่ยม" in name:
        base = setting_value(settings, "box_square")
    elif "มินิ" in name and ("เซ็ต" in name or "เซต" in name):
        base = setting_value(settings, "box_mini_set")
    else:
        size = getattr(product, "size", None)
        base = settings.get(f"box_{size}", setting_value(settings, "box_10"))

    if Decimal(str(getattr(product, "box_price", 0) or 0)) == ZERO:
        return base  # ราคาขายรวมกล่อง → ต้องหักต้นทุนกล่องเสมอ
    return base if with_box else ZERO


@dataclass(frozen=True)
class ProductEstimate:
    grams: int
    dough_cost: Decimal
    box_cost: Decimal
    label_cost: Decimal
    total_cost: Decimal
    revenue: Decimal
    gross_profit: Decimal
    margin_percent: Decimal


def estimate_product(
    product,
    with_box: bool = False,
    settings: dict | None = None,
    dough_per_gram: Decimal | None = None,
) -> ProductEstimate:
    """กำไรขั้นต้นต่อแผ่น (ไม่รวมค่าขนส่ง) จากราคาขายจริง + ต้นทุนที่แอดมินกำหนด"""
    settings = settings if settings is not None else load_cost_settings()
    if dough_per_gram is None:
        dough_per_gram = dough_cost_per_gram()
    grams = grams_for_product(product) or 0
    dough = money(dough_per_gram * grams)
    box = money(box_cost_for_product(product, with_box, settings))
    label = setting_value(settings, "label_per_piece")
    total = dough + box + label
    revenue = Decimal(str(product.price)) + (
        Decimal(str(getattr(product, "box_price", 0) or 0)) if with_box else ZERO
    )
    profit = revenue - total
    margin = (profit / revenue * HUNDRED) if revenue else ZERO
    return ProductEstimate(
        grams=grams,
        dough_cost=dough,
        box_cost=box,
        label_cost=label,
        total_cost=total,
        revenue=money(revenue),
        gross_profit=money(profit),
        margin_percent=money(margin),
    )


def assumed_shipping_cost(trays: int, settings: dict | None = None) -> Decimal:
    """ต้นทุนค่าขนส่งที่คาดว่าต้องจ่าย (สมมติ) ตามจำนวนถาดรวมในออเดอร์"""
    settings = settings if settings is not None else load_cost_settings()
    tiers = [
        (int(setting_value(settings, "shipping_tier1_max")), setting_value(settings, "shipping_tier1_cost")),
        (int(setting_value(settings, "shipping_tier2_max")), setting_value(settings, "shipping_tier2_cost")),
        (int(setting_value(settings, "shipping_tier3_max")), setting_value(settings, "shipping_tier3_cost")),
        (None, setting_value(settings, "shipping_over_cost")),
    ]
    for limit, cost in sorted(tiers, key=lambda t: (t[0] is None, t[0] or 0)):
        if limit is None or trays <= limit:
            return cost
    return tiers[-1][1]


@dataclass(frozen=True)
class OrderEstimate:
    trays: int
    item_revenue: Decimal
    shipping_revenue: Decimal
    item_cost: Decimal
    shipping_cost: Decimal
    total_revenue: Decimal
    total_cost: Decimal
    gross_profit: Decimal
    margin_percent: Decimal


def estimate_order(order, settings: dict | None = None, dough_per_gram: Decimal | None = None) -> OrderEstimate:
    """กำไรขั้นต้นของทั้งออเดอร์ (ราคาขาย/ค่าส่งจริง − ต้นทุนที่แอดมินกำหนด)"""
    settings = settings if settings is not None else load_cost_settings()
    if dough_per_gram is None:
        dough_per_gram = dough_cost_per_gram()
    item_revenue = ZERO
    item_cost = ZERO
    trays = 0
    for item in order.items.all():
        qty = int(item.quantity)
        trays += qty
        item_revenue += Decimal(str(item.price)) * qty + (
            Decimal(str(item.box_fee or 0)) * qty if item.with_box else ZERO
        )
        item_cost += estimate_product(
            item.product, item.with_box, settings, dough_per_gram
        ).total_cost * qty

    shipping_revenue = Decimal(str(getattr(order, "shipping_fee", 0) or 0))
    shipping_cost = assumed_shipping_cost(trays, settings)
    total_revenue = item_revenue + shipping_revenue
    total_cost = item_cost + shipping_cost
    profit = total_revenue - total_cost
    margin = (profit / total_revenue * HUNDRED) if total_revenue else ZERO
    return OrderEstimate(
        trays=trays,
        item_revenue=money(item_revenue),
        shipping_revenue=money(shipping_revenue),
        item_cost=money(item_cost),
        shipping_cost=money(shipping_cost),
        total_revenue=money(total_revenue),
        total_cost=money(total_cost),
        gross_profit=money(profit),
        margin_percent=money(margin),
    )
