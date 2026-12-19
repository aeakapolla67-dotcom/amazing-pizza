# Lab 6: GitHub Repository & Mini Project Delivery

**วิชา:** 1145 102 Software Engineering
**โครงการ:** Amazing Pizza — ระบบสั่งซื้อแป้งพิซซ่าสำเร็จรูปออนไลน์
**ผู้จัดทำ:** นายเอกพล แรกเรียง (67114540666)
**วันที่:** 19 ธันวาคม 2569

---

## 1. GitHub URL ที่ส่ง

> **https://github.com/aeakapolla67-dotcom/amazing-pizza**

| รายการ | ค่า |
|--------|-----|
| เจ้าของ repo | `aeakapolla67-dotcom` |
| ชื่อ repo | `amazing-pizza` |
| การมองเห็น | Public (อาจารย์เปิดตรวจได้ทันที) |
| Default branch | `main` |
| Branch ที่ใช้งานพัฒนา | `microservices` (push ขึ้น GitHub แล้วเช่นกัน) |
| จำนวน commit | 22 commits (รวม commit เอกสาร Lab 6 นี้) |
| ช่วงเวลา commit | 2 – 19 ธันวาคม 2569 |

---

## 2. Mini Project ที่ push

โปรเจกต์ที่ push คือระบบร้าน Amazing Pizza ที่ทำงานได้จริงตามแผนใน Lab 2–4:

- Django 5.2 + PostgreSQL
- สมัคร/ล็อกอิน (username หรือ email + Google OAuth)
- ค้นหา/ดูสินค้า, ตะกร้า AJAX, Checkout, ค่าส่งตามจำนวนถาด
- PromptPay QR + อัปโหลดสลิป + OCR ตรวจสลิป
- ติดตามออเดอร์, ยกเลิก, ใบเสร็จ
- แดชบอร์ดแอดมิน, จัดการออเดอร์/สินค้า/ผู้ใช้/สิทธิ์
- แชท AI ลูกค้า/แอดมิน (Gemini) + rate limit
- Docker Compose สำหรับ production (web + db + ocr + nginx)

### 2.1 หลักฐานว่าระบบทำงานได้ (ณ วันที่ส่ง)

```text
python manage.py check
System check identified no issues (0 silenced).

python manage.py test accounts products
Ran 134 tests in 128.046s
OK
```

---

## 3. วิธีรันโปรเจกต์

```powershell
# 1) สร้าง virtual environment และติดตั้ง dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2) คัดลอก env ตัวอย่าง แล้วแก้ค่า DB/อีเมล/AI ตามเครื่อง
Copy-Item .env.example .env

# 3) เตรียมฐานข้อมูล
python manage.py migrate
python manage.py seed_products

# 4) รันเซิร์ฟเวอร์
python manage.py runserver
```

เปิดที่ `http://localhost:8000`

> หมายเหตุ: `.env` ถูก ignore ไม่ถูก push ขึ้น GitHub — ใช้ `.env.example` เป็นต้นแบบ

---

## 4. ประวัติการ commit (หลักฐานการ commit ต่อเนื่อง)

| # | Commit | วันที่ | สาระสำคัญ |
|---|--------|--------|-----------|
| 1 | `1378708` | 2026-12-02 | โครงโปรเจกต์ Django + เอกสาร Lab 4 + Docker |
| 2 | `0a6fb05` | 2026-12-02 | gitignore ไฟล์ `.env.*` ทั้งหมด |
| 3 | `40abccf` | 2026-12-03 | checkpoint ก่อนแยก microservices |
| 4 | `bce69e2` | 2026-12-03 | แยก OCR เป็น service (phase 1) |
| 5 | `a865b4a` | 2026-12-03 | ทำ web image ให้เล็กลง |
| 6 | `5d5f588` | 2026-12-03 | ทดลอง async queue (phase 2) |
| 7 | `6f7f903` | 2026-12-03 | แก้ `run_in_background` ที่ถูกเขียนทับ |
| 8 | `24154d2` | 2026-12-03 | ยกเลิก async queue กลับไปตรวจสลิปแบบ sync |
| 9 | `8774e0a` | 2026-12-03 | ปรับ UI มือถือ + touch target |
| 10 | `7c28f69` | 2026-12-03 | ปรับ product grid บนมือถือ |
| 11 | `80d83f5` | 2026-12-03 | cache-bust CSS |
| 12 | `b78cedf` | 2026-12-03 | แก้ปัญหา Thai encoding ใน template/CSS |
| 13 | `338c852` | 2026-12-03 | ปรับ hero บนมือถือ |
| 14 | `d967ffb` | 2026-12-03 | ใช้ product-grid กับหน้าแรก |
| 15 | `f99c784` | 2026-12-03 | กู้คืนเอกสารที่ถูกลบ |
| 16 | `5738dd5` | 2026-12-19 | ความปลอดภัย: สิทธิ์แอดมิน, POST-only, ตรวจสลิป |
| 17 | `a974d9e` | 2026-12-19 | ใช้ `json_script` กัน XSS |
| 18 | `0284c25` | 2026-12-19 | production nginx + env template |
| 19 | `7a18392` | 2026-12-19 | รวมเอกสาร Lab 2–4 ไว้ใน `lab/` |
| 20 | `a170f93` | 2026-12-19 | เอกสารส่งงาน Lab 6 + URL GitHub |
| 21 | `3622834` | 2026-12-19 | เตรียม production: health check, cache, static, nginx, hardening |
| 22 | (commit นี้) | 2026-12-19 | อัปเดตหลักฐานผลทดสอบเป็น 134 tests |

---

## 5. การเชื่อมโยงกับแผนใน Lab 4

| Sprint | งานในแผน | หลักฐานใน repo |
|--------|----------|----------------|
| Sprint 0 | ตั้งโปรเจกต์/DB/Docker | `manage.py`, `requirements.txt`, `docker-compose.yml` |
| Sprint 1 | Account + Catalog | `accounts/`, `products/views.py`, `products/search.py` |
| Sprint 2 | Cart + Checkout + Orders | `products/cart.py`, `checkout`, `orders` |
| Sprint 3 | Payment/OCR + Admin | `products/ocr.py`, `products/admin_views.py` |
| Sprint 4 | AI + Dashboard | `products/ai_*.py`, `products/templates/products/admin/` |

---

## 6. หมายเหตุด้านความปลอดภัย

- ไม่มีไฟล์ `.env` หรือ secret ถูก push (`.gitignore` ครอบคลุม `.env.*`)
- ไฟล์ตัวอย่างใช้เฉพาะค่า placeholder: `.env.example` (ไฟล์เดียวสำหรับ dev + production)
- ประวัติ git ถูกทำความสะอาดไม่ให้มีไฟล์ขนาดใหญ่ผิดปกติ (style.css ที่เสียหายจากการบันทึกด้วย PowerShell ถูกแทนด้วยเวอร์ชัน UTF-8 ที่ถูกต้อง)
