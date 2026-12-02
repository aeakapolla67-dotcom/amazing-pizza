from decimal import Decimal

from django.db import migrations
from django.utils.text import slugify


SIZE_PRODUCTS = [
    (3, "มินิ 3 นิ้ว", Decimal("3.00"), Decimal("0.00"), 100,
     "แป้งพิซซ่าพรีเบค อบสุก 80% ขนาด 3 นิ้ว ราคารวมกล่องแล้ว ขั้นต่ำ 100 แผ่น"),
    (5, "แป้งพิซซ่าขนาด5นิ้ว", Decimal("12.00"), Decimal("2.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 5 นิ้ว สำหรับเด็กหรืออาหารว่าง"),
    (6, "แป้งพิซซ่าขนาด6นิ้ว", Decimal("14.00"), Decimal("2.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 6 นิ้ว กำลังดีสำหรับ1ท่าน"),
    (7, "แป้งพิซซ่าขนาด7นิ้ว", Decimal("15.00"), Decimal("3.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 7 นิ้ว"),
    (8, "แป้งพิซซ่าขนาด8นิ้ว", Decimal("20.00"), Decimal("7.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 8 นิ้ว ยอดนิยมที่สุด"),
    (9, "แป้งพิซซ่าขนาด9นิ้ว", Decimal("25.00"), Decimal("5.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 9 นิ้ว"),
    (10, "แป้งพิซซ่าขนาด10นิ้ว", Decimal("27.00"), Decimal("5.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 10 นิ้ว สำหรับ2-3ท่าน"),
    (12, "แป้งพิซซ่าขนาด12นิ้ว", Decimal("35.00"), Decimal("15.00"), 1,
     "แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 12 นิ้ว ใหญ่ที่สุด สำหรับปาร์ตี้"),
]

EXTRA_PRODUCTS = [
    ("แป้งพิซซ่าสี่เหลี่ยม", "แป้งพิซซ่าสี่เหลี่ยม ราคารวมค่ากล่องแล้ว",
     Decimal("27.00"), Decimal("5.00")),
    ("แป้งพิซซ่าสี่เหลี่ยมยาว", "แป้งพิซซ่าสี่เหลี่ยมยาว ราคารวมกล่องแล้ว",
     Decimal("20.00"), Decimal("0.00")),
    ("เซ็ตมินิ", "เซ็ตมินิ ขนาด 3 นิ้ว ราคารวมกล่องแล้ว",
     Decimal("25.00"), Decimal("0.00")),
]


def forwards(apps, schema_editor):
    Product = apps.get_model("products", "Product")
    Category = apps.get_model("products", "Category")

    category = Category.objects.filter(name="พิซซ่า").first()

    for size, name, price, box_price, min_qty, description in SIZE_PRODUCTS:
        product = Product.objects.filter(size=size).order_by("id").first()
        if product is None:
            product = Product(size=size, slug=slugify(name, allow_unicode=True))
        product.name = name
        product.price = price
        product.box_price = box_price
        product.min_order_qty = min_qty
        product.description = description
        product.is_active = True
        if category is not None:
            product.category = category
        product.save()

    for name, description, price, box_price in EXTRA_PRODUCTS:
        Product.objects.update_or_create(
            name=name,
            defaults={
                "slug": slugify(name, allow_unicode=True),
                "size": None,
                "price": price,
                "box_price": box_price,
                "min_order_qty": 1,
                "description": description,
                "is_active": True,
                "category": category,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0024_product_box_price_product_min_order_qty"),
    ]

    operations = [
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
