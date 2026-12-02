"""สร้าง/คืนค่าสมมติต้นทุน–กำไรลงตารางที่แอดมินแก้ได้

⚠️ ข้อมูลที่สร้างเป็นค่าที่ทีมพัฒนากำหนดเอง ไม่ใช่ข้อมูลจากร้านจริง
รันครั้งแรกหลัง deploy หรือเมื่อต้องการกลับไปค่าตั้งต้น
"""
from django.core.management.base import BaseCommand

from products.cost_model import dough_cost_per_gram, seed_defaults


class Command(BaseCommand):
    help = "สร้าง/คืนค่าสมมติต้นทุน–กำไร (ข้อมูลสมมติ ไม่ใช่ข้อมูลจากร้านจริง)"

    def handle(self, *args, **options):
        seed_defaults()
        self.stdout.write(self.style.SUCCESS(
            "สร้างค่าสมมติแล้ว — ต้นทุนแป้ง "
            f"{dough_cost_per_gram()} บาท/กรัม (ค่าสมมติที่ทีมกำหนดเอง)"
        ))
        self.stdout.write(
            "แก้ไขได้ที่ /admin-dashboard/cost-assumptions/ "
            "(เฉพาะผู้ที่มีสิทธิ์ can_edit_cost_assumptions)"
        )
