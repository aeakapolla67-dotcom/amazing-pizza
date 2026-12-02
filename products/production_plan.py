"""แบ่งคิวผลิตแป้งเป็นรอบ ๆ ละ 11,000 กรัม (เฉพาะฝั่งแอดมิน)

กฎที่เจ้าของร้านให้ไว้ 23 Nov 2026:
- น้ำหนักแป้งต่อแผ่นตามขนาด: 3/40 5/60 6/70 7/100 8/150 9/180 10/200 12/230
  สี่เหลี่ยม 9x9 = 190, สี่เหลี่ยมยาว = 100
- 1 รอบผลิตได้ประมาณ 11,000 กรัม (น้ำหนักแป้งก่อนอบ) **ยอมรับ ±100 กรัม**
  → ช่วงที่ถือว่า “ครบรอบ” คือ 10,900–11,100 กรัม
- ลำดับความสำคัญ: Flash Express → บขส/ขนส่งอื่น → รับที่ร้าน
- อนุญาตแยกออเดอร์ข้ามรอบได้ แต่ “ห้ามเหลือข้ามรอบ” → แต่ละรอบคำนวณแยกกัน
  ถ้ารอบไหนยังต่ำกว่า 10,900 ให้แจ้ง “ขาดอีก X กรัมจะถึง 10,900g” ให้แอดมินตัดสินใจ
"""
from dataclasses import dataclass

from django.db.models import Q
from django.utils import timezone

ROUND_CAPACITY_GRAMS = 11000
ROUND_TOLERANCE_GRAMS = 100
ROUND_MIN_GRAMS = ROUND_CAPACITY_GRAMS - ROUND_TOLERANCE_GRAMS   # 10,900
ROUND_MAX_GRAMS = ROUND_CAPACITY_GRAMS + ROUND_TOLERANCE_GRAMS   # 11,100

DOUGH_GRAMS_BY_SIZE = {
    3: 40,
    5: 60,
    6: 70,
    7: 100,
    8: 150,
    9: 180,
    10: 200,
    12: 230,
}
SQUARE_GRAMS = 190
SQUARE_LONG_GRAMS = 100

PLAN_STATUSES = ["paid", "shipping"]


@dataclass
class Piece:
    order_id: int
    customer: str
    product: str
    grams: int
    priority: int
    priority_label: str
    carrier_label: str


def grams_per_piece(product):
    """น้ำหนักแป้ง 1 แผ่นเป็นกรัม — None ถ้าเป็นสินค้าที่ไม่มีข้อมูลในตาราง"""
    name = getattr(product, "name", "") or ""
    if "สี่เหลี่ยมยาว" in name:
        return SQUARE_LONG_GRAMS
    if "สี่เหลี่ยม" in name:
        return SQUARE_GRAMS
    return DOUGH_GRAMS_BY_SIZE.get(getattr(product, "size", None))


def priority_for_order(order):
    """ลำดับที่ต้องขึ้นรอบก่อน: 1=Flash, 2=ขนส่งอื่น/บขส, 3=รับที่ร้าน"""
    if order.payment_method == "pickup":
        return 3, "รับที่ร้าน"
    carrier = (order.carrier or "").strip().lower()
    if "flash" in carrier or "แฟลช" in carrier:
        return 1, "Flash"
    return 2, "ขนส่ง/บขส"


def _summarise_round(pieces, grams, number):
    grouped = {}
    for piece in pieces:
        key = (piece.priority, piece.order_id, piece.product, piece.carrier_label)
        row = grouped.setdefault(key, {
            "priority": piece.priority,
            "priority_label": piece.priority_label,
            "order_id": piece.order_id,
            "customer": piece.customer,
            "product": piece.product,
            "carrier_label": piece.carrier_label,
            "qty": 0,
            "grams": 0,
        })
        row["qty"] += 1
        row["grams"] += piece.grams

    items = sorted(grouped.values(), key=lambda r: (r["priority"], r["order_id"], r["product"]))
    return {
        "number": number,
        "grams": grams,
        "capacity": ROUND_CAPACITY_GRAMS,
        "min_grams": ROUND_MIN_GRAMS,
        "max_grams": ROUND_MAX_GRAMS,
        "deficit": max(0, ROUND_MIN_GRAMS - grams),
        "full": ROUND_MIN_GRAMS <= grams <= ROUND_MAX_GRAMS,
        "items": items,
    }


def _pack_rounds(pieces):
    """จัด pieces เข้ารอบโดยไม่ให้เกิน 11,100g (เป้า 11,000 ±100) — รอบแรกได้ของ priority สูงสุดก่อน
    ในกลุ่ม priority เดียวกันเลือกชิ้นที่ใหญ่ที่สุดที่ยังใส่ได้ เพื่อให้รอบเต็มที่สุดเท่าที่จะเป็นไปได้"""
    groups = {}
    for piece in pieces:
        groups.setdefault(piece.priority, []).append(piece)
    ordered_groups = [groups[key] for key in sorted(groups)]
    for group in ordered_groups:
        group.sort(key=lambda piece: -piece.grams)

    rounds = []
    while any(ordered_groups):
        current = []
        grams = 0
        while True:
            if not any(ordered_groups):
                break
            capacity_left = ROUND_MAX_GRAMS - grams
            # กลุ่มแรกในลำดับคือpriority สูงสุด — อย่าไปหยิบของกลุ่มต่ำกว่ามาใส่รอบนี้
            first_group = next(group for group in ordered_groups if group)
            fitting = [piece for piece in first_group if piece.grams <= capacity_left]
            if not fitting:
                break
            piece = max(fitting, key=lambda p: p.grams)
            first_group.remove(piece)
            current.append(piece)
            grams += piece.grams
            if grams >= ROUND_MAX_GRAMS:
                break

        if not current:  # กัน loop ค้างถ้ามีข้อมูลผิดปกติ
            break
        rounds.append(_summarise_round(current, grams, len(rounds) + 1))
    return rounds


def build_plan(queue_date=None, statuses=None):
    """คืน plan ของคิวผลิตวันที่ระบุ (default = วันนี้) จากออเดอร์ที่ชำระแล้ว"""
    from .models import OrderItem

    queue_date = queue_date or timezone.localdate()
    statuses = statuses or PLAN_STATUSES
    rows = (
        OrderItem.objects
        .select_related("order", "product")
        .filter(
            order__status__in=statuses,
        )
        .filter(
            Q(order__queue_date=queue_date)
            | Q(order__queue_date__isnull=True, order__created_at__date=queue_date)
        )
        .order_by("order_id", "id")
    )

    pieces = []
    unknown = []
    for row in rows:
        grams = grams_per_piece(row.product)
        if not grams:
            unknown.append({
                "order_id": row.order_id,
                "product": row.product.name,
                "qty": row.quantity,
            })
            continue
        priority, label = priority_for_order(row.order)
        for _ in range(int(row.quantity)):
            pieces.append(Piece(
                order_id=row.order_id,
                customer=row.order.customer_name,
                product=row.product.name,
                grams=grams,
                priority=priority,
                priority_label=label,
                carrier_label=row.order.CARRIER_LABELS.get(
                    row.order.carrier, row.order.carrier or "-"
                ),
            ))

    rounds = _pack_rounds(pieces)
    return {
        "queue_date": queue_date,
        "capacity": ROUND_CAPACITY_GRAMS,
        "tolerance": ROUND_TOLERANCE_GRAMS,
        "min_grams": ROUND_MIN_GRAMS,
        "max_grams": ROUND_MAX_GRAMS,
        "total_grams": sum(piece.grams for piece in pieces),
        "round_count": len(rounds),
        "full_round_count": sum(1 for r in rounds if r["full"]),
        "rounds": rounds,
        "unknown_products": unknown,
    }


def format_plan_for_admin(plan):
    """ข้อความสำหรับ AI แอดมิน (deterministic — ไม่ให้ LLM คำนวณเอง)"""
    if not plan["rounds"]:
        text = f"คิวผลิต {plan['queue_date']:%d/%m/%Y}: ยังไม่มีออเดอร์แป้งที่ต้องผลิต"
    else:
        lines = [
            f"🏭 แบ่งรอบผลิต {plan['queue_date']:%d/%m/%Y} — รอบละ ~{plan['capacity']:,}g "
            f"(ยอมรับ {plan['min_grams']:,}–{plan['max_grams']:,}g) "
            f"รวม {plan['total_grams']:,}g / {plan['round_count']} รอบ"
        ]
        for rnd in plan["rounds"]:
            status = "ครบรอบ" if rnd["full"] else f"ขาดอีก {rnd['deficit']:,}g จะถึง {rnd['min_grams']:,}g"
            lines.append(f"รอบ {rnd['number']}: {rnd['grams']:,}g — {status}")
            for item in rnd["items"]:
                lines.append(
                    f"  • [{item['priority_label']}] #PX{item['order_id']} {item['customer']} "
                    f"— {item['product']} ×{item['qty']} = {item['grams']:,}g "
                    f"({item['carrier_label']})"
                )
        text = "\n".join(lines)

    if plan["unknown_products"]:
        text += "\n⚠️ สินค้าที่ไม่มีน้ำหนักในตาราง (ไม่ได้รวมในรอบ): " + ", ".join(
            f"#PX{u['order_id']} {u['product']} ×{u['qty']}" for u in plan["unknown_products"]
        )
    return text
