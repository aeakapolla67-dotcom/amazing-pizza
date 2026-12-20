# Deployment & Demo Guide

> **สถานะปัจจุบัน (20 Dec 2026):** ระบบรันผ่าน Docker Compose + Cloudflare Quick Tunnel บน HTTPS ได้แล้ว (`/healthz/` = 200, หน้าเว็บหลัก = 200) — ลิงก์ Quick Tunnel เป็นลิงก์ชั่วคราวและเปลี่ยนทุกครั้งที่รัน ส่วนโดเมน `amezing.com` ยังต้องเปลี่ยน nameservers ที่ GoDaddy ไป Cloudflare ก่อนจึงจะรัน named tunnel ได้ (ดู README หัวข้อ Deploy ขึ้นเว็บ และ `scripts/publish-public.ps1`) เอกสารนี้เป็น checklist สำหรับนำระบบขึ้น server ทดสอบ/ส่งงาน กรอกผลจริงด้านล่างหลัง deploy เสร็จแล้ว **ห้ามใส่ URL ปลอมหรือ secret ลงไฟล์นี้**

---

## 1. สิ่งที่ต้องเตรียมก่อน deploy

- Python 3.11 + `.venv` (หรือ virtualenv อื่น) และ `pip install -r requirements.txt`
- PostgreSQL: สร้าง database/user ตาม README และตรวจว่า user มีสิทธิ์ที่จำเป็น
- `.env` คัดลอกจาก `.env.example` แล้วกรอกให้ครบ:
  - `DJANGO_SECRET_KEY`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS=<domain>`
  - `DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT`
  - `EMAIL_HOST_USER/EMAIL_HOST_PASSWORD/DEFAULT_FROM_EMAIL/EMAIL_TIMEOUT` (แนะนำ `EMAIL_TIMEOUT=5` กัน SMTP ค้างหน้า checkout)
  - `GEMINI_API_KEY`, `GEMINI_ADMIN_API_KEY`
  - `GEMINI_CUSTOMER_MODEL` / `GEMINI_ADMIN_MODEL` (ค่าเริ่มต้น `gemini-3.1-flash-lite` — เร็ว/เสถียรสุดที่วัดได้ ~1.4–2.2 วิต่อ token แรก); `GEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite`; `GEMINI_REASONING_EFFORT=minimal` (เว้นว่างถ้าโมเดลไม่รองรับพารามิเตอร์นี้)
  - `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`
  - `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_CHANNEL_SECRET`, `LINE_ADMIN_USER_ID`
  - `PROMPTPAY_NUMBER`, `ADMIN_URL`, `ADMIN_EMAIL`, `SHOP_NAME`, `SLIP_RETENTION_DAYS`
- Google Cloud Console → Authorized redirect URI ต้องเป็น `https://<domain>/accounts/google/login/callback/` และเปิด Test users ถ้า consent screen อยู่โหมด Testing
- CSRF trusted origins: เพิ่ม `https://<domain>` ใน `CSRF_TRUSTED_ORIGINS` ของ `config/settings.py` (หรือผ่าน env ถ้าเพิ่มในภายหลัง)

## 2. คำสั่งรันบน server

### 2.1 Production env (ต้องทำก่อนรัน)

คัดลอก `.env.example` เป็น `.env` แล้วแก้ค่าให้ครบ (เทมเพลตเดียว — ค่าเริ่มต้นเป็น production) โดยเฉพาะ:

- `DJANGO_DEBUG=False`
- `DJANGO_SECRET_KEY` สุ่มอย่างน้อย 50 ตัวอักษร:
  `python -c "import secrets; print(secrets.token_urlsafe(64))"`
- `DJANGO_ALLOWED_HOSTS=<domain>` และ `CSRF_TRUSTED_ORIGINS=https://<domain>`
- `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `SECURE_SSL_REDIRECT=True`
- `TRUST_X_REAL_IP=1` เมื่อรันหลัง nginx ที่เขียน `X-Real-IP` (compose ตั้งให้อัตโนมัติ) — ถ้าไม่ตั้ง rate limit จะเห็นทุกคนเป็น IP เดียวกัน
- `PROMPTPAY_NUMBER` ต้องเป็นเลขเดียวกับที่ใช้รับเงินจริง (เว็บกับ OCR อ่านค่าจากที่เดียวกันแล้ว)
- `CACHE_BACKEND=db` — ให้ rate limit ใช้ร่วมกันทุก gunicorn worker (entrypoint รัน `createcachetable` ให้)
- `USE_MANIFEST_STATIC=1` — static แบบ hashed/compressed (entrypoint รัน `collectstatic` ให้; nginx เสิร์ฟไฟล์จาก volume)
- `SERVE_MEDIA=0` — ให้ nginx เสิร์ฟ `/media/` (ตั้ง `1` เฉพาะแพลตฟอร์มที่ไม่มี reverse proxy)
- `SECURE_HSTS_INCLUDE_SUBDOMAINS=True`, `SECURE_HSTS_PRELOAD=True` — ผ่าน `check --deploy` (ปิดได้ถ้ามี subdomain ที่ยังไม่ใช่ HTTPS)

จากนั้น `python manage.py check --deploy` ต้องไม่เหลือ warning

### 2.2 รันแบบ Docker Compose (แนะนำสำหรับขึ้นเว็บจริง)

`docker-compose.yml` มี 4 service: **web (gunicorn) → nginx → db (PostgreSQL 18) + ocr (FastAPI/EasyOCR)** พร้อม health check ทุกส่วน

```bash
cp .env.example .env                 # แก้ค่าโดเมน/รหัสผ่าน/คีย์จริงก่อน
docker compose up -d --build
docker compose ps                    # รอทุก service เป็น healthy
curl -fsS http://localhost:${WEB_PORT:-8000}/healthz/
# → {"status": "ok", "database": "up"}

docker compose exec web python manage.py createsuperuser   # ครั้งแรก
docker compose exec web python manage.py seed_assumed_costs # ค่าครั้งแรก
docker compose exec web python manage.py check --deploy
```

- `web` ไม่เปิด port ออก host ตรง ๆ — เข้าผ่าน `nginx` (`WEB_PORT`) เท่านั้น
- entrypoint รัน `migrate` → `createcachetable` → `collectstatic` → seed (ถ้าเปิด `SEED_*`) → gunicorn (`GUNICORN_WORKERS` ค่าเริ่มต้น 3, `--max-requests 1000`)
- volume ที่ต้องสำรอง: `pgdata` (DB), `media` (รูปสินค้า/สลิป), `easyocr`/`torch` (โมเดล OCR — โหลดใหม่ได้)
- log: console + ไฟล์ `/app/logs/django.log` (หมุนที่ 10 MB × 5 ไฟล์) และ Docker json-file หมุน 10 MB × 3
- TLS: terminate ที่ proxy ด้านนอก (Cloudflare/Caddy/IIS) แล้วส่ง `X-Forwarded-Proto: https` มาที่ `http://127.0.0.1:${WEB_PORT}` (nginx ภายในส่งต่อให้ Django) หรือเพิ่มใบรับรองใน `docker/nginx.conf`

### 2.3 รันด้วยมือบน server (ไม่ใช้ Docker)

```bash
python manage.py migrate
python manage.py seed_assumed_costs   # ครั้งแรก/หลังคืนค่า — สร้างค่าสมมติต้นทุน–กำไร (ไม่ใช่ข้อมูลร้านจริง)
python manage.py collectstatic --noinput
python manage.py check --deploy
python manage.py createsuperuser      # ครั้งแรกเท่านั้น
python manage.py test accounts products   # ควรผ่าน 134/134 ก่อนปล่อย (ตัด test ที่เกี่ยวข้อง 1 ตัวตามนโยบายความลับของเจ้าของร้าน)
```

กำหนดสิทธิ์แก้ต้นทุน (ทำครั้งแรกหลัง `createsuperuser`):

1. เปิด `/admin/` → **Groups** → สร้าง Group เช่น `Cost Editors`
2. เลือก permission `products | assumed ingredient | Can edit assumed cost data (admin only)` ใส่ Group นี้ (permission อื่นไม่จำเป็น)
3. ใส่เฉพาะแอดมินที่อนุญาตให้แก้ต้นทุนเข้า Group — staff ที่ไม่มีสิทธิ์ยังดู dashboard ได้ แต่ไม่เห็นลิงก์/เมนูแก้ต้นทุนและเข้า URL ตรง ๆ ไม่ได้
4. ปรับเปลี่ยนสมาชิก Group ได้ตลอด; ทุกการแก้ถูกบันทึกชื่อผู้แก้/เวลา/ค่าเก่า→ใหม่ในตาราง "ประวัติการแก้ไข"

รันเซิร์ฟเวอร์ทดสอบภายใน:

```bash
python manage.py runserver 0.0.0.0:8000
```

สำหรับ production ควรใช้ WSGI/ASGI server เช่น `gunicorn config.wsgi:application` + reverse proxy (Nginx/IIS) และให้ proxy เสิร์ฟ `/static/` และ `/media/` เอง — `docker-compose.yml` มี service `nginx` ให้แล้ว (เสิร์ฟ `/static/`, `/media/` และ proxy ไป gunicorn ที่ port 8000 ภายใน) เข้าจากภายนอกที่ `WEB_PORT` (ค่าเริ่มต้น 8000) โดย TLS ควร terminate ที่ proxy ด้านนอกหรือเพิ่มใบรับรองใน `docker/nginx.conf`

## 3. ตั้งงานประจำ (และสิ่งที่ยังไม่ได้ทำให้อัตโนมัติ)

- ลบสลิปเก่า: `python manage.py cleanup_old_slips` — ตั้ง cron/Task Scheduler ให้รันทุกวัน (เช่น `docker compose exec -T web python manage.py cleanup_old_slips` เวลา 03:00)
- สำรอง DB ด้วย `pg_dump` ก่อน deploy และหลังเปลี่ยนโครงสร้าง:
  `docker compose exec -T db pg_dump -U pizza_user pizza_db > backup_pizza_$(date +%F).sql`
- สำรอง `media` volume (รูปสินค้า/สลิป) แยกจาก DB — ดูคำสั่งใน README
- ตรวจสุขภาพระบบด้วย `GET /healthz/` (คืน 200 เมื่อต่อ PostgreSQL ได้, 503 เมื่อไม่ได้) — ใช้กับ uptime monitor ได้
- log หมุนอัตโนมัติแล้ว (Django 10 MB × 5 ไฟล์, Docker 10 MB × 3 ไฟล์) — ไม่ต้องตั้ง logrotate เพิ่ม
- พอร์ต `web` ภายในไม่เปิดออก host; เปิดเฉพาะ `WEB_PORT` ที่ nginx — อย่าเปลี่ยนให้ expose gunicorn ตรง

## 4. Demo script (แนะนำให้แสดงตามลำดับนี้)

1. หน้าแรก → ค้นหา "10" → เปิด `/products/10/` → ดูราคา/ค่ากล่อง/รีวิว
2. เพิ่มสินค้าลงตะกร้าแบบไม่ reload → สลับ "ใส่กล่อง" → ดูยอดรวมสด
3. Login (username หรือ email) → เลือกที่อยู่ → ใส่คูปอง → ดู preview ส่วนลด → Checkout
4. ทดสอบกันซ้ำ: กด "ยืนยันคำสั่งซื้อ" ซ้ำเร็วๆ หลังหน้าเริ่มโหลด → ปุ่มจะล็อกและไม่สร้าง Order ซ้ำ; ถ้า refresh หลังหน้าค้างให้ดูสถานะที่ `/my-orders/` แทนการกดส่งใหม่
5. หน้า success → สแกน PromptPay QR → อัปโหลดสลิปทดสอบ → ดูผล OCR/reason code
6. `/my-orders/` → เปิด order_detail → ดู tracking/invoice
7. `/admin-dashboard/` → dashboard/orders/production/forecast/review-analysis
8. **ต้นทุน–กำไร (ข้อมูลสมมติ เฉพาะแอดมินที่มีสิทธิ์):** เปิด `/admin-dashboard/cost-assumptions/` → ชี้คำเตือน "ค่าสมมติที่ทีมพัฒนากำหนดเอง ไม่ใช่ข้อมูลจากร้านจริง" → แก้ราคาแป้งสาลี 25 → 250 → กดบันทึก → ดูต้นทุนแป้ง (0.024232 → 0.159232 บาท/กรัม) และกำไรขั้นต้นในตารางเปลี่ยนทันที → เปิด "ประวัติการแก้ไข" จะเห็นชื่อผู้แก้/เวลา/ค่าเดิม→ใหม่ → กด "คืนค่าตั้งต้น" → ประวัติบันทึกการคืนค่าด้วย (ตัวเลขในสไลด์เป็น snapshot ค่าตั้งต้น ณ 24 Nov 2569)
9. กลับหน้าร้าน (ไม่ล็อกอิน) → ค้นหาคำว่า "ต้นทุน/กำไร/ค่าสมมติ" ต้องไม่พบเลย (ผลคำนวณอยู่ในหน้าแอดมินเท่านั้น)
10. แชท AI ลูกค้า: ถามเมนู/คูปอง/ออเดอร์ล่าสุด/เพิ่มสินค้าด้วยข้อความ
11. แชท AI แอดมิน: ถามยอดขาย/สลิปที่ต้องเช็คเอง/รีวิว
12. (ถ้าต้องการเทียบความเร็วโมเดล) `python manage.py benchmark_ai --run --model gemini-3.1-flash-lite` แล้วเทียบกับ `--model gemini-3.5-flash-lite` / `--model gemini-3.6-flash` — คำสั่งนี้ใช้โควตาจริง ให้รันเฉพาะตอนทดสอบ (เพิ่ม `--key admin` เพื่อวัดฝั่งแอดมิน)

## 5. ผลการ deploy จริง (กรอกหลังทำ)

| รายการ | ค่า |
|--------|-----|
| URL ที่ใช้งาน | Cloudflare Quick Tunnel (HTTPS) — ตรวจ `/healthz/` = 200 วันที่ 20 Dec 2026; ลิงก์ชั่วคราว เปลี่ยนทุกครั้งที่รัน; โดเมน `amezing.com` รอเปลี่ยน NS ที่ GoDaddy → Cloudflare |
| วันที่ deploy | 20 Dec 2026 (public preview) |
| วิธีรัน (runserver / gunicorn / IIS / อื่น) | Docker Compose (web gunicorn + nginx + PostgreSQL 18 + OCR) + Cloudflare Quick Tunnel (`scripts/publish-public.ps1`) |
| ผล `check --deploy` | ผ่าน — `System check identified no issues (0 silenced).` |
| Google OAuth บนโดเมนจริง | _ยังไม่ได้ทดสอบ_ |
| LINE / SMTP จริง | _ยังไม่ได้ทดสอบ_ |
| UAT โดยเจ้าของร้าน | _ยังไม่ได้ทำ — ดู `TEST_CASES_AND_UAT.md` ข้อ 4.8_ |
| กำหนดสิทธิ์แก้ต้นทุนให้ Group ที่เลือก | _ยังไม่ได้ทำ_ |
| `seed_assumed_costs` บน server จริง | _ยังไม่ได้ทำ_ |
