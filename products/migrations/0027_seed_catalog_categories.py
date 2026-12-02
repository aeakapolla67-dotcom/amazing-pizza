from django.db import migrations


class Migration(migrations.Migration):
    """เดิมใช้ seed หมวดหมู่ตัวอย่าง แต่เจ้าของร้านแจ้งว่าไม่ต้องแสดงหมวดหมู่สินค้า
    (ขายแค่แป้งพิซซ่า) จึงเปลี่ยนเป็น no-op เพื่อไม่ให้ DB ใหม่มีข้อมูลที่ไม่ใช้
    """

    dependencies = [
        ("products", "0026_order_request_token_and_more"),
    ]

    operations = []
