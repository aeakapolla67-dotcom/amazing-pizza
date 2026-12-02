import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.utils.text import slugify
from products.models import Category, Product

# ── หมวดหมู่ ──
cats = [
    {'name': 'พิซซ่า', 'icon': '🍕', 'order': 1},
    {'name': 'เครื่องดื่ม', 'icon': '🥤', 'order': 2},
    {'name': 'ของทานเล่น', 'icon': '🍟', 'order': 3},
    {'name': 'พิซซ่าซีซั่น', 'icon': '🎉', 'order': 4},
]

cat_map = {}
for cd in cats:
    cat, _ = Category.objects.get_or_create(name=cd['name'], defaults=cd)
    cat_map[cd['name']] = cat
    print(f'  Category: {cat.name} (ID={cat.pk})')

# ── สินค้าตามขนาด (size, ชื่อ, ราคา, ค่ากล่อง/ชิ้น, ขั้นต่ำ, รายละเอียด) ──
size_products = [
    (3, 'มินิ 3 นิ้ว', 3, 0, 100, 'แป้งพิซซ่าพรีเบค อบสุก 80% ขนาด 3 นิ้ว ราคารวมกล่องแล้ว ขั้นต่ำ 100 แผ่น'),
    (5, 'แป้งพิซซ่าขนาด5นิ้ว', 12, 2, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 5 นิ้ว สำหรับเด็กหรืออาหารว่าง'),
    (6, 'แป้งพิซซ่าขนาด6นิ้ว', 14, 2, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 6 นิ้ว กำลังดีสำหรับ1ท่าน'),
    (7, 'แป้งพิซซ่าขนาด7นิ้ว', 15, 3, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 7 นิ้ว'),
    (8, 'แป้งพิซซ่าขนาด8นิ้ว', 20, 7, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 8 นิ้ว ยอดนิยมที่สุด'),
    (9, 'แป้งพิซซ่าขนาด9นิ้ว', 25, 5, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 9 นิ้ว'),
    (10, 'แป้งพิซซ่าขนาด10นิ้ว', 27, 5, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 10 นิ้ว สำหรับ2-3ท่าน'),
    (12, 'แป้งพิซซ่าขนาด12นิ้ว', 35, 15, 1, 'แป้งพิซซ่าพรีเบค อบสุก80% ขนาด 12 นิ้ว ใหญ่ที่สุด สำหรับปาร์ตี้'),
]

for size, name, price, box_price, min_qty, desc in size_products:
    product = Product.objects.filter(size=size).order_by('id').first()
    if product is None:
        product = Product(size=size, slug=slugify(name, allow_unicode=True))
    product.name = name
    product.category = cat_map['พิซซ่า']
    product.description = desc
    product.price = price
    product.box_price = box_price
    product.min_order_qty = min_qty
    product.is_active = True
    product.save()

# ── สินค้าที่ไม่ใช่ขนาดกลม (size=None) ──
extra_products = [
    ('แป้งพิซซ่าสี่เหลี่ยม', 'แป้งพิซซ่าสี่เหลี่ยม ราคารวมค่ากล่องแล้ว', 27, 5),
    ('แป้งพิซซ่าสี่เหลี่ยมยาว', 'แป้งพิซซ่าสี่เหลี่ยมยาว ราคารวมกล่องแล้ว', 20, 0),
    ('เซ็ตมินิ', 'เซ็ตมินิ ขนาด 3 นิ้ว ราคารวมกล่องแล้ว', 25, 0),
]

for name, desc, price, box_price in extra_products:
    Product.objects.update_or_create(
        name=name,
        defaults={
            'slug': slugify(name, allow_unicode=True),
            'category': cat_map['พิซซ่า'],
            'description': desc,
            'price': price,
            'box_price': box_price,
            'min_order_qty': 1,
            'is_active': True,
        },
    )

print(f'\nUpdated {len(size_products)} size products and {len(extra_products)} extra products')
print('Done!')
