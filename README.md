# 🍕 Amazing Pizza E-commerce

เว็บขายแป้งพิซซ่าสำเร็จรูป (Django 5.2 + PostgreSQL) — ระบบสั่งซื้อออนไลน์พร้อมตรวจสลิปโอนเงินอัตโนมัติ (OCR), แชทบอท AI, แจ้งเตือนผ่าน LINE/Email

**ที่อยู่ร้าน:** [อเมซิ่ง พิซซ่า สาขา47 อุบลราชธานี (อุปลีสาน2)](https://maps.app.goo.gl/A5yzh64uv1oSDZbD9) · เปิด 15:00–23:00 น. · โทร 083-440-8596 (ตั้งค่าได้ใน `.env`)

รายละเอียดสถาปัตยกรรม/โมเดล/ฟีเจอร์ทั้งหมด ดูที่ [`context.md`](context.md)
รายงานสรุปโปรเจกต์ (บทที่ 1–5) ดูที่ [`docs/FinalReport.md`](docs/FinalReport.md)
เอกสาร use case/ER ดูที่ [`docs/USECASE_ER_SPEC.md`](docs/USECASE_ER_SPEC.md)
ตาราง Test Cases + ผลทดสอบ + UAT checklist ดูที่ [`docs/TEST_CASES_AND_UAT.md`](docs/TEST_CASES_AND_UAT.md)
แนวทาง deploy + demo scripts ดูที่ [`docs/DEPLOYMENT_AND_DEMO.md`](docs/DEPLOYMENT_AND_DEMO.md)
บันทึกการแก้บั๊ก/ตัดสินใจทางเทคนิค ดูที่ [`docs/PROBLEMS_LOG.md`](docs/PROBLEMS_LOG.md)
เอกสาร Lab 4 (Agile Execution & Sprint 0) ดูที่ [`docs/Lab4_Agile_Execution_Sprint0.md`](docs/Lab4_Agile_Execution_Sprint0.md) · [ฉบับ Word](docs/Lab4_Agile_Execution_Sprint0.docx) · [พรีวิวบอร์ด](docs/lab4_board_preview.html)

## การคำนวณต้นทุน–หักกำไร (เห็นเฉพาะหน้าแอดมินเท่านั้น)

ระบบมีฟังก์ชัน **คำนวณหาต้นทุนและหักกำไรขั้นต้น** แสดงผลใน **หน้าแดชบอร์ดแอดมิน `/admin-dashboard/` เท่านั้น** — ไม่แสดงบนหน้าร้าน/หน้าลูกค้า และไม่ส่งออกทาง API สาธารณะ ผลที่เห็นคือ รายได้ − ต้นทุน (วัตถุดิบ/กล่อง-ถุง/ค่าขนส่ง) = กำไรขั้นต้น พร้อม margin

**แก้ได้เฉพาะแอดมินที่ได้รับสิทธิ์** (`products.can_edit_cost_assumptions` — ตั้งผ่าน Group ใน `/admin/`) ที่ `/admin-dashboard/cost-assumptions/` (เมนู “ต้นทุน–กำไร (สมมติ)” จะโผล่เฉพาะคนที่มีสิทธิ์) — เพิ่ม/แก้/ลบชื่อวัตถุดิบ, ราคาต่อกก., สัดส่วนสูตร, ค่ากล่อง/ถุง และค่าส่ง → กดบันทึกแล้วระบบคำนวณใหม่ทันที (มีปุ่มคืนค่าตั้งต้น) · ผลรวมสัดส่วนแสดงสดและยืนยันก่อนบันทึกถ้าไม่ครบ 100% · **ทุกการแก้มีประวัติระบุชื่อผู้แก้/เวลา/ค่าเก่า→ใหม่** · staff ที่ไม่มีสิทธิ์หรือลูกค้าเข้า URL ตรง ๆ ไม่ได้

⚠️ ราคาวัตถุดิบ · สัดส่วนสูตร · ต้นทุนกล่อง/ถุง · ค่าขนส่งที่ใช้คำนวณเป็น **ค่าสมมติที่ทีมพัฒนากำหนดเอง ไม่ใช่ข้อมูลจากร้านจริง และไม่สะท้อนต้นทุนที่แท้จริงของร้าน** · ตัวเลขในสไลด์/เอกสารเป็น **snapshot ของค่าตั้งต้น ณ 24 Nov 2569** (ถ้าแก้ราคาสดตอนสาธิต ผลคำนวณจะเปลี่ยนตาม) · รายละเอียดดูที่ [`docs/COST_PROFIT_ASSUMPTIONS.md`](docs/COST_PROFIT_ASSUMPTIONS.md)

## Tech Stack
Django 5.2 · PostgreSQL · Bootstrap 5.3 · Google Gemini API (AI chat) · EasyOCR (ตรวจสลิป) · LINE Messaging API

## Setup

### 1. สร้าง virtual environment และติดตั้ง dependencies
```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. ตั้งค่า environment variables
คัดลอก `.env.example` เป็น `.env` แล้วกรอกค่าให้ครบ (ต้องมี `DB_PASSWORD` และ `DJANGO_SECRET_KEY` เป็นอย่างน้อย — ไม่มี fallback):
```bash
copy .env.example .env
```
> `.env.example` ตั้งค่าเริ่มต้นเป็น production (Docker) — ถ้ารัน dev บนเครื่องด้วย `runserver` ให้สลับค่า dev ตาม comment ด้านบนของ `.env.example` (`DJANGO_DEBUG=True`, `DB_HOST=localhost`, `SECURE_SSL_REDIRECT=False` ฯลฯ)

### 3. สร้างฐานข้อมูล PostgreSQL
```sql
CREATE DATABASE pizza_db;
CREATE USER pizza_user WITH PASSWORD 'your_db_password';
GRANT ALL PRIVILEGES ON DATABASE pizza_db TO pizza_user;
```

### 4. รัน migrations และสร้างค่าสมมติต้นทุน
```bash
python manage.py migrate
python manage.py seed_assumed_costs   # ครั้งแรก — สร้าง 6 วัตถุดิบ + 19 การตั้งค่า (ค่าสมมติ ไม่ใช่ข้อมูลร้านจริง)
```

### 5. สร้าง superuser (สำหรับเข้า admin)
```bash
python manage.py createsuperuser
```
จากนั้นใน `/admin/` → **Groups** → สร้าง Group (เช่น `Cost Editors`) แล้วให้สิทธิ์ `products | assumed ingredient | Can edit assumed cost data (admin only)` และเพิ่มเฉพาะแอดมินที่อนุญาตให้แก้ต้นทุน (ดู [`docs/DEPLOYMENT_AND_DEMO.md`](docs/DEPLOYMENT_AND_DEMO.md) ข้อ 2)

### 6. รันเซิร์ฟเวอร์
```bash
python manage.py runserver
```
เปิด `http://localhost:8000`

## คำสั่งที่ใช้บ่อย
```bash
python manage.py collectstatic            # รวม static files
python manage.py migrate                  # อัปเดตฐานข้อมูลตาม migration ล่าสุด
python manage.py seed_assumed_costs       # สร้าง/คืนค่าสมมติต้นทุน–กำไร (ค่าสมมติที่ทีมกำหนดเอง)
python manage.py test accounts products   # รันชุดทดสอบ (134 tests — ผ่านทั้งหมด; ตัด test ที่เกี่ยวข้อง 1 ตัวตามนโยบายความลับของเจ้าของร้าน)
```

## Deploy ขึ้นเว็บ (Production)

ระบบพร้อม deploy แบบคอนเทนเนอร์: **web (gunicorn) + nginx + PostgreSQL 18 + OCR service** — มี health check, shared cache สำหรับ rate limit, static แบบ hashed/compressed, log หมุนอัตโนมัติ และ HTTPS-hardening ครบ

### 1. เตรียม environment
```bash
cp .env.example .env
```
`.env.example` เป็นเทมเพลตเดียว (ค่าเริ่มต้นเป็น production) — แก้ค่าที่จำเป็นใน `.env`:
- `DJANGO_SECRET_KEY` — สุ่มด้วย `python -c "import secrets; print(secrets.token_urlsafe(64))"`
- `DJANGO_ALLOWED_HOSTS` — โดเมนจริง เช่น `shop.example.com,www.shop.example.com` (compose เติม `localhost,127.0.0.1` ให้สำหรับ health check)
- `CSRF_TRUSTED_ORIGINS` — `https://shop.example.com,https://www.shop.example.com`
- `DB_PASSWORD` — รหัสผ่านฐานข้อมูลที่แข็งแรง
- `EMAIL_*`, `DEFAULT_FROM_EMAIL`, `GEMINI_*`, `LINE_*`, `GOOGLE_OAUTH_*` ตามที่ใช้จริง
- `PROMPTPAY_NUMBER` — ต้องตรงกับเลขพร้อมเพย์ที่ร้านใช้รับเงินจริง (ทั้ง QR และ OCR อ่านค่าเดียวกันแล้ว)
- `WEB_PORT` — พอร์ตที่ nginx เปิดออก (ค่าเริ่มต้น `8000`)

### 2. รันทั้ง stack
```bash
docker compose up -d --build
docker compose ps
docker compose logs -f web
```
- entrypoint จะรอ DB → `migrate` → `createcachetable` (เมื่อ `CACHE_BACKEND=db`) → `collectstatic` → seed (ถ้าเปิด) → เริ่ม gunicorn อัตโนมัติ
- ตรวจ health: `curl -fsS http://localhost:8000/healthz/` → `{"status": "ok", "database": "up"}`
- ครั้งแรกสร้างผู้ดูแล: `docker compose exec web python manage.py createsuperuser`
- สร้างค่าสมมติต้นทุน–กำไร: `docker compose exec web python manage.py seed_assumed_costs`

### 3. โดเมน + HTTPS (Cloudflare Tunnel หรือ reverse proxy)
- **พรีวิวสาธารณะทันที (ไม่ต้องมีโดเมน/บัญชี Cloudflare):**
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1
  ```
  สคริปต์จะเปิด Docker stack + Cloudflare Quick Tunnel, เติม `.trycloudflare.com` ใน `.env` ให้อัตโนมัติ แล้วพิมพ์ลิงก์ `https://<random>.trycloudflare.com` ที่ใช้งานได้จริง — ลิงก์จะอยู่นานเท่าที่เครื่องนี้เปิดอยู่ (สำหรับทดสอบ/ส่งงาน)
- **โดเมนจริง `amezing.com` + `www.amezing.com`:**
  1. เพิ่มโดเมนเข้า Cloudflare account แล้วเปลี่ยน nameservers ที่ registrar (ปัจจุบันคือ GoDaddy) เป็น nameserver ของ Cloudflare จนสถานะเป็น **Active** (ทำจากโค้ดไม่ได้)
  2. รัน:
     ```powershell
     powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1 -Mode named
     ```
     ครั้งแรกจะเปิด browser ให้ login Cloudflare แล้วสร้าง/ผูก tunnel + DNS record ให้เอง
  3. ตรวจ: `curl -fsS https://amezing.com/healthz/` ต้องได้ `{"status": "ok", "database": "up"}`
- ถ้ามี server อยู่แล้วและไม่ใช้ Tunnel: ชี้ DNS มาที่ server แล้ววาง reverse proxy ด้านนอก (Caddy / IIS / nginx host) เพื่อ terminate TLS → ส่งต่อไปที่ `http://127.0.0.1:${WEB_PORT}`
- proxy ด้านนอกควรส่ง `X-Forwarded-Proto: https` (และ `X-Forwarded-For`) เข้ามา — nginx ภายในส่งต่อให้ Django ผ่าน `SECURE_PROXY_SSL_HEADER`
- Google OAuth: เพิ่ม `https://<domain>/accounts/google/login/callback/` ใน Authorized redirect URIs (ถ้าใช้ quick tunnel ให้เพิ่ม `https://<random>.trycloudflare.com/accounts/google/login/callback/` ด้วย)
- ตรวจก่อนเปิดใช้จริง: `docker compose exec web python manage.py check --deploy` ต้องไม่มี warning
- ⚠️ **Cloudflare Pages / Workers แบบ static deploy โปรเจกต์นี้ไม่ได้** — ระบบต้องรัน Django + PostgreSQL + OCR เป็น container หากเห็น error `Could not detect a directory containing static files` แปลว่าเลือกแพลตฟอร์มผิด ไม่ใช่บั๊กของเว็บ ให้ใช้ Docker + Tunnel/VPS ตามด้านบน

### 4. สำรองข้อมูลและงานประจำ
```bash
# สำรองฐานข้อมูล
docker compose exec -T db pg_dump -U pizza_user pizza_db > backup_pizza_$(date +%F).sql
# สำรองไฟล์อัปโหลด (media volume)
docker run --rm -v amazing-pizza_media:/data -v "$PWD":/backup alpine tar czf /backup/media_$(date +%F).tar.gz -C /data .
# ลบสลิปเก่าทุกวัน (ตั้ง cron/Task Scheduler)
docker compose exec -T web python manage.py cleanup_old_slips
```
> ไฟล์อัปโหลดและ static อยู่ใน named volumes (`media`, `staticfiles`) — ต้องสำรอง `media` แยกจากฐานข้อมูล

## Lab 4 — Trello Board (Agile Execution)
ข้อมูลบอร์ดทั้งหมดอยู่ใน `docs/lab4_board.json` (9 คอลัมน์ · 12 labels · 37 การ์ด · 213 checklist) และสร้างบอร์ดจริงได้ด้วยสคริปต์:
```bash
python scripts/trello_setup.py --dry-run   # พรีวิว ไม่เรียก API
python scripts/trello_setup.py --apply     # สร้างจริง — สคริปต์จะถาม Key/Token ให้เอง
python scripts/board_preview.py            # สร้าง docs/lab4_board_preview.html (ดูบอร์ดแบบไม่ต้องใช้ Trello)
python scripts/md_to_docx.py docs/Lab4_Agile_Execution_Sprint0.md
```
> `--apply` จะเปิดหน้า https://trello.com/apps/admin และถาม API Key/Token ทางหน้าจอให้เอง (ทำครั้งเดียว) · ครั้งแรกต้องสร้าง app ก่อนแล้วเลือก “My app doesn't use Power-Up capabilities” · เติม `--mark-done` ถ้าต้องการติ๊ก checklist ว่าเสร็จทั้งหมด

## รูปสินค้า (เตรียมรูปไว้ก่อนวันงาน)
- อัปโหลดทีละรูปผ่านหน้าแอดมินได้ที่ `/admin-dashboard/products/<id>/edit/` → ช่อง “รูปภาพ”
- ถ้ามีหลายรูป: วางไฟล์ใน `image_staging/` แล้วตั้งชื่อเป็น `product-<id>.jpg` (ดู id สินค้าใน `image_staging/mapping.csv`) หรือกรอกชื่อไฟล์เองใน `mapping.csv`
  ```bash
  python manage.py import_product_images --dry-run   # ตรวจก่อน ไม่แก้อะไร
  python manage.py import_product_images             # นำเข้าจริง + สร้าง thumbnail
  ```
  ไฟล์ต้นฉบับใน `image_staging/` จะไม่ถูกลบ · ไม่ต้องรัน `collectstatic` สำหรับรูปสินค้า · ดูรายละเอียดใน `image_staging/README.txt`

## Google Login Setup (ต้องทำเองครั้งเดียว)
เว็บนี้รองรับ "เข้าสู่ระบบด้วย Google" ผ่าน `django-allauth` — ต้องสร้าง OAuth credentials เอง (ทำแทนให้ไม่ได้เพราะต้อง login ด้วย Google account ของคุณ):

1. ไปที่ [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials)
2. สร้างโปรเจกต์ใหม่ (หรือใช้โปรเจกต์เดิม) → **Create Credentials → OAuth client ID**
3. ถ้ายังไม่เคยตั้งค่า OAuth consent screen จะต้องตั้งก่อน — เลือก **External**, กรอกชื่อแอป/อีเมลติดต่อ (ใช้โหมด **Testing** ได้เลยสำหรับตอนสอบ/dev ไม่ต้องขอ verify จาก Google)
4. Application type เลือก **Web application**
5. ใส่ **Authorized redirect URIs**:
   - Dev: `http://localhost:8000/accounts/google/login/callback/`
   - Production: `https://<your-domain>/accounts/google/login/callback/`
6. กด Create จะได้ **Client ID** และ **Client Secret** — เอาไปใส่ใน `.env`:
   ```
   GOOGLE_OAUTH_CLIENT_ID=...
   GOOGLE_OAUTH_CLIENT_SECRET=...
   ```
7. รันเซิร์ฟเวอร์ใหม่ แล้วกดปุ่ม "เข้าสู่ระบบด้วย Google" ที่หน้า login ได้เลย

**หมายเหตุ**: ถ้า login ด้วย Google โหมด Testing บน consent screen ต้องเพิ่มอีเมลผู้ทดสอบ (Test users) ใน Google Cloud Console ก่อน ไม่งั้น Google จะปฏิเสธ

## ลบรูปสลิปเก่าอัตโนมัติ (Slip Retention)
รูปสลิปโอนเงินของออเดอร์ที่**จบแล้ว** (completed/cancelled) และเก่ากว่า `SLIP_RETENTION_DAYS` วัน (ค่า default 30 วัน ตั้งใน `.env`) จะถูกลบไฟล์ทิ้งเพื่อประหยัดพื้นที่ — **ลบเฉพาะไฟล์รูป ข้อมูลออเดอร์ยังอยู่ครบ**

**รันด้วยมือ**:
```bash
python manage.py cleanup_old_slips              # ลบจริง
python manage.py cleanup_old_slips --dry-run     # ดูก่อนว่าจะลบอะไรบ้าง ไม่ลบจริง
python manage.py cleanup_old_slips --days 60     # override จำนวนวันชั่วคราว
```

**ตั้งให้รันอัตโนมัติทุกวัน (Windows Task Scheduler)**:
1. เปิด Task Scheduler → Create Basic Task
2. Trigger: Daily
3. Action: Start a program
   - Program: `D:\projectend3\.venv\Scripts\python.exe`
   - Arguments: `manage.py cleanup_old_slips`
   - Start in: `D:\projectend3`

## หมายเหตุ
- ต้องใช้ PostgreSQL เท่านั้น (ไม่มี SQLite fallback)
- ฟีเจอร์ AI chat ต้องมี `GEMINI_API_KEY` ใน `.env` ไม่งั้นแชทบอทจะตอบว่าปิดปรับปรุง
- ฟีเจอร์ OCR ตรวจสลิปทำงานได้โดยไม่ต้องตั้งค่าเพิ่ม (ใช้ EasyOCR โหลดโมเดลอัตโนมัติครั้งแรกที่ใช้งาน)
