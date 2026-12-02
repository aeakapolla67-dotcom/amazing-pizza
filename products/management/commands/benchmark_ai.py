"""วัดความเร็ว AI จริงด้วย key ของโปรเจกต์ (ใช้โควตาจริง -> ต้องใส่ --run)"""
import sys
import time

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from products._ai_client import (
    _DEFAULT_MAX_TOKENS,
    stream_admin_completion,
    stream_customer_completion,
)


def _force_utf8_stdout():
    """กัน console Windows (cp874) crash ตอนพิมพ์ภาษาไทย/emoji ในคำตอบ AI"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


_force_utf8_stdout()


class Command(BaseCommand):
    help = (
        "ทดสอบความเร็ว Gemini 1 รอบ: "
        "python manage.py benchmark_ai --run [--model gemini-3.1-flash-lite] "
        "[--key customer|admin] [--message '...']"
    )

    def add_arguments(self, parser):
        parser.add_argument("--run", action="store_true", help="ยืนยันว่าจะใช้โควตาจริง")
        parser.add_argument("--model", default=None, help="ชื่อโมเดล (default ตาม settings)")
        parser.add_argument("--key", choices=("customer", "admin"), default="customer")
        parser.add_argument("--message", default="สวัสดี มีเมนูอะไรแนะนำไหม")

    def handle(self, *args, **opts):
        if not opts["run"]:
            self.stdout.write(
                "นี่คือการเรียก Gemini จริง (ใช้โควตา) — รันอีกครั้งพร้อม --run "
                "ถ้าต้องการวัดความเร็ว"
            )
            return

        is_admin = opts["key"] == "admin"
        api_key = (
            settings.GEMINI_ADMIN_API_KEY if is_admin else settings.GEMINI_API_KEY
        )
        if not api_key:
            raise CommandError("ไม่พบ Gemini API key ใน .env")

        model = opts["model"] or (
            settings.GEMINI_ADMIN_MODEL if is_admin else settings.GEMINI_CUSTOMER_MODEL
        )
        messages = [{"role": "user", "content": opts["message"]}]
        # เรียกผ่าน public function เพื่อให้ทดสอบ fallback 503/quota/โมเดลสำรองด้วย
        stream = stream_admin_completion if is_admin else stream_customer_completion

        started = time.monotonic()
        first_chunk_at = None
        chunks = []
        try:
            for chunk in stream(
                model=model,
                messages=messages,
                temperature=0.7,
                max_tokens=_DEFAULT_MAX_TOKENS,
            ):
                if first_chunk_at is None:
                    first_chunk_at = time.monotonic() - started
                chunks.append(chunk)
        except Exception as e:
            raise CommandError(f"เรียก AI ไม่สำเร็จ: {e}") from e
        total = time.monotonic() - started

        reply = "".join(chunks).strip().replace("\n", " ")
        self.stdout.write(self.style.SUCCESS(f"model       : {model} (อาจ fallback อัตโนมัติ)"))
        self.stdout.write(f"key         : {opts['key']}")
        self.stdout.write(
            f"first token : {first_chunk_at:.2f}s" if first_chunk_at
            else "first token : none (empty reply)"
        )
        self.stdout.write(f"total       : {total:.2f}s / {len(chunks)} chunks")
        self.stdout.write(f"reply       : {reply[:200]}")
