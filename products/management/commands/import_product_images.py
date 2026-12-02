"""นำรูปสินค้าจากโฟลเดอร์ staging เข้า media/products และผูกกับ Product ให้อัตโนมัติ

ค่าเริ่มต้นจะหาไฟล์ชื่อ ``product-<id>.<jpg|jpeg|png|webp>`` ใน ``image_staging/``
เช่น ``product-19.jpg`` คือรูปของสินค้า id 19 (ดูรายการ id ได้ใน ``mapping.csv``)

ถ้าอยากใช้ชื่อไฟล์เดิมของตัวเอง ให้กรอกใน ``mapping.csv`` แล้วรันด้วย ``--mapping``

ตัวอย่าง:
    python manage.py import_product_images --dry-run
    python manage.py import_product_images
    python manage.py import_product_images --overwrite
    python manage.py import_product_images --mapping image_staging/mapping.csv
"""
import csv
import hashlib
import re
import shutil
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from products.models import Product

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _safe_stem(value: str) -> str:
    """ทำชื่อไฟล์ให้ปลอดภัยกับ URL (ASCII เท่านั้น)"""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-_")
    return cleaned or "image"


def _short_hash(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()[:8]


class Command(BaseCommand):
    help = "นำรูปสินค้าจาก image_staging/ เข้า media/products และผูกกับสินค้า"

    def add_arguments(self, parser):
        parser.add_argument(
            "--source",
            default=str(settings.BASE_DIR / "image_staging"),
            help="โฟลเดอร์ต้นทาง (default: image_staging/)",
        )
        parser.add_argument(
            "--mapping",
            default=None,
            help="ไฟล์ CSV ที่มีคอลัมน์ product_id,filename (ถ้าไม่ใส่จะหาไฟล์ product-<id>.* เอง)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="แสดงสิ่งที่จะทำ แต่ไม่คัดลอกไฟล์และไม่แก้ฐานข้อมูล",
        )
        parser.add_argument(
            "--overwrite",
            action="store_true",
            help="แทนที่รูปเดิมของสินค้าที่มีรูปอยู่แล้ว",
        )

    def handle(self, *args, **options):
        source = Path(options["source"]).expanduser()
        dry_run = options["dry_run"]
        overwrite = options["overwrite"]

        if not source.is_dir():
            raise CommandError(f"ไม่พบโฟลเดอร์ต้นทาง: {source}")

        media_products = Path(settings.MEDIA_ROOT) / "products"
        if not dry_run:
            media_products.mkdir(parents=True, exist_ok=True)

        rows = self._collect_rows(source, options.get("mapping"))
        if not rows:
            self.stdout.write(self.style.WARNING(
                "ไม่พบรูปที่จะนำเข้า — วางไฟล์ชื่อ product-<id>.jpg ใน "
                f"{source} หรือกรอก mapping.csv"
            ))
            return

        imported = skipped = failed = 0

        for product_id, filename in rows:
            product = Product.objects.filter(pk=product_id).first()
            if product is None:
                self.stdout.write(self.style.ERROR(f"ข้าม: ไม่พบสินค้า id={product_id}"))
                failed += 1
                continue

            image_path = self._resolve_image(source, product_id, filename)
            if image_path is None:
                self.stdout.write(self.style.ERROR(
                    f"ข้าม: ไม่พบไฟล์รูปของสินค้า #{product_id} ({product.name})"
                ))
                failed += 1
                continue

            if image_path.suffix.lower() not in IMAGE_EXTENSIONS:
                self.stdout.write(self.style.ERROR(
                    f"ข้าม: นามสกุลไฟล์ไม่รองรับ {image_path.name} "
                    f"(รองรับ {', '.join(sorted(IMAGE_EXTENSIONS))})"
                ))
                failed += 1
                continue

            if product.image and not overwrite:
                self.stdout.write(self.style.WARNING(
                    f"ข้าม: #{product_id} {product.name} มีรูปอยู่แล้ว "
                    "(ใช้ --overwrite ถ้าต้องการเปลี่ยน)"
                ))
                skipped += 1
                continue

            dest_name = (
                f"product-{product_id}-{_safe_stem(image_path.stem)}-"
                f"{_short_hash(image_path)}{image_path.suffix.lower()}"
            )
            dest_path = media_products / dest_name

            if dry_run:
                self.stdout.write(
                    f"[DRY RUN] #{product_id} {product.name}: "
                    f"{image_path.name} -> media/products/{dest_name}"
                )
                imported += 1
                continue

            try:
                shutil.copy2(image_path, dest_path)
                product.image = f"products/{dest_name}"
                product.save()  # สร้าง thumbnail 400x400 ให้อัตโนมัติ
            except Exception as exc:  # noqa: BLE001 - รายงานแล้วไปตัวต่อไป
                self.stdout.write(self.style.ERROR(
                    f"ผิดพลาด: #{product_id} {product.name}: {exc}"
                ))
                failed += 1
                continue

            self.stdout.write(self.style.SUCCESS(
                f"OK #{product_id} {product.name}: {image_path.name} -> {dest_name}"
            ))
            imported += 1

        label = "จะนำเข้า" if dry_run else "นำเข้า"
        self.stdout.write("")
        self.stdout.write(
            f"สรุป: {label} {imported} รูป, ข้าม {skipped}, ผิดพลาด {failed}"
        )
        if dry_run:
            self.stdout.write(self.style.WARNING(
                "[DRY RUN] ยังไม่มีการคัดลอกไฟล์หรือแก้ฐานข้อมูล"
            ))
        else:
            self.stdout.write(
                "รูปจะแสดงบนหน้าเว็บทันที (ไม่ต้องรัน collectstatic)"
            )

    def _collect_rows(self, source: Path, mapping: str | None):
        """คืนค่า list ของ (product_id, filename หรือ '')"""
        if mapping:
            mapping_path = Path(mapping).expanduser()
            if not mapping_path.is_file():
                raise CommandError(f"ไม่พบไฟล์ mapping: {mapping_path}")
            rows = []
            with mapping_path.open(encoding="utf-8-sig", newline="") as fh:
                reader = csv.DictReader(fh)
                if not reader.fieldnames or "product_id" not in reader.fieldnames:
                    raise CommandError(
                        "mapping.csv ต้องมีหัวคอลัมน์ product_id และ filename"
                    )
                for line_no, row in enumerate(reader, start=2):
                    raw_id = (row.get("product_id") or "").strip()
                    filename = (row.get("filename") or "").strip()
                    if not raw_id and not filename:
                        continue
                    try:
                        product_id = int(raw_id)
                    except (TypeError, ValueError):
                        self.stdout.write(self.style.ERROR(
                            f"ข้ามบรรทัด {line_no}: product_id ไม่ใช่ตัวเลข ({raw_id!r})"
                        ))
                        continue
                    rows.append((product_id, filename))
            return rows

        # ไม่มี mapping: หาไฟล์ product-<id>.* ในโฟลเดอร์ต้นทาง
        rows = []
        for path in sorted(source.iterdir()):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
                continue
            match = re.fullmatch(r"product-(\d+)", path.stem, re.IGNORECASE)
            if match:
                rows.append((int(match.group(1)), path.name))
        return rows

    def _resolve_image(self, source: Path, product_id: int, filename: str):
        if filename:
            candidate = (source / filename).resolve()
            try:
                candidate.relative_to(source.resolve())
            except ValueError:
                self.stdout.write(self.style.ERROR(
                    f"ข้าม: path ของสินค้า #{product_id} ออกนอกโฟลเดอร์ staging"
                ))
                return None
            return candidate if candidate.is_file() else None

        for path in sorted(source.iterdir()):
            if (
                path.is_file()
                and path.suffix.lower() in IMAGE_EXTENSIONS
                and path.stem.lower() == f"product-{product_id}"
            ):
                return path
        return None
