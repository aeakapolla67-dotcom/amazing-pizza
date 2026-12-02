import os, json, base64
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
import django
django.setup()
from django.db import connection
from django.core.files.base import ContentFile
from products.models import Product, Category, Order, OrderItem, OrderLog

# ── 1. Export สินค้า ──
print('1. Exporting products...')
products_data = []
for p in Product.objects.all().select_related('category'):
    img_data = None
    if p.image and p.image.name:
        try:
            with open(p.image.path, 'rb') as f:
                img_data = base64.b64encode(f.read()).decode()
        except Exception as e:
            print(f'   Warning: cannot read image for {p.name}: {e}')

    products_data.append({
        'category': p.category.name if p.category else None,
        'name': p.name,
        'slug': p.slug,
        'description': p.description,
        'price': str(p.price),
        'size': p.size,
        'box_price': str(p.box_price),
        'min_order_qty': p.min_order_qty,
        'image_name': p.image.name if p.image else None,
        'image_data': img_data,
        'is_active': p.is_active,
        'is_featured': p.is_featured,
    })
print(f'   Exported {len(products_data)} products')

# ── 2. Export หมวดหมู่ ──
categories_data = list(Category.objects.all().values('name', 'icon', 'order'))

# ── 3. ลบข้อมูลเก่า ──
print('2. Clearing old data...')
OrderItem.objects.all().delete()
OrderLog.objects.all().delete()
Order.objects.all().delete()
Product.objects.all().delete()
Category.objects.all().delete()

with connection.cursor() as cursor:
    for t in ['products_product', 'products_order', 'products_orderitem', 'products_orderlog', 'products_category']:
        cursor.execute(f"ALTER SEQUENCE {t}_id_seq RESTART WITH 1")
print('   Done, all IDs reset')

# ── 4. Import หมวดหมู่ ──
print('3. Importing categories...')
cat_map = {}
for cd in categories_data:
    cat = Category.objects.create(name=cd['name'], icon=cd['icon'], order=cd['order'])
    cat_map[cd['name']] = cat
print(f'   Imported {len(categories_data)} categories')

# ── 5. Import สินค้า ──
print('4. Importing products...')
for pd in products_data:
    cat = cat_map.get(pd['category'])
    p = Product(
        category=cat,
        name=pd['name'],
        slug=pd['slug'],
        description=pd['description'],
        price=pd['price'],
        size=pd.get('size'),
        box_price=pd.get('box_price', '5'),
        min_order_qty=pd.get('min_order_qty', 1),
        is_active=pd['is_active'],
        is_featured=pd['is_featured'],
    )
    if pd['image_data'] and pd['image_name']:
        img_bytes = base64.b64decode(pd['image_data'])
        p.image.save(pd['image_name'], ContentFile(img_bytes), save=False)
    p.save()
    print(f'   ID {p.pk}: {p.name}')

print()
print('✅ Reset เสร็จเรียบร้อย!')
print(f'   สินค้า {len(products_data)} รายการ (ID เริ่ม 1)')
print(f'   หมวดหมู่ {len(categories_data)} รายการ')
print(f'   ออเดอร์ถูกลบทั้งหมด (ID เริ่ม 1)')
print(f'   รูปสินค้าใน media/products/ ยังอยู่ครบ')
