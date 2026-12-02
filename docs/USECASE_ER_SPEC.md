# Amazing Pizza E-commerce — Use Case & ER Diagram Specification

> เอกสารนี้ใช้เป็น input สำหรับสั่ง AI สร้าง diagram (PlantUML / Mermaid / draw.io)
> ระบบ: เว็บขายแป้งพิซซ่าสำเร็จรูป (Django 5.2 + PostgreSQL)

---

## 1. ACTORS

| Actor | คำอธิบาย |
|-------|----------|
| **Guest / ลูกค้าทั่วไป** | ผู้ใช้ที่ยังไม่ login — เรียกดูสินค้า, ค้นหา, ใส่ตะกร้าได้ (session-based cart) |
| **Customer / ลูกค้า** | ผู้ใช้ที่ login แล้ว — สั่งซื้อ, ชำระเงิน, รีวิว, จัดการที่อยู่/โปรไฟล์ได้ |
| **Admin / แอดมิน** | staff (`is_staff=True`) — จัดการสินค้า/ออเดอร์/ผู้ใช้, ดูแดชบอร์ด, ใช้ AI แอดมิน |
| **External System: Google Gemini AI** | gemini-2.5-flash — แชทลูกค้า, แชทแอดมิน, วิเคราะห์ sentiment รีวิว |
| **External System: OCR (EasyOCR)** | ตรวจสอบสลิปโอนเงินอัตโนมัติ |
| **External System: Email/LINE** | ส่ง notification แจ้งสถานะออเดอร์ |

---

## 2. USE CASE LIST (15 use cases)

| UC | ชื่อ | Actor หลัก | Include / Extend |
|----|------|-----------|------------------|
| UC-01 | สมัครสมาชิก | Guest | include: ส่ง Email Verification |
| UC-02 | เข้าสู่ระบบ | Guest/Admin | — |
| UC-03 | ค้นหา/เรียกดูสินค้า | Guest | — |
| UC-04 | จัดการตะกร้าสินค้า | Guest | — |
| UC-05 | สั่งซื้อสินค้า (Checkout) | Customer | include: คำนวณค่าส่ง, ตรวจสอบคูปอง; extend: ใช้คูปอง |
| UC-06 | ชำระเงิน PromptPay + อัปโหลดสลิป | Customer | include: ตรวจสอบสลิปด้วย OCR |
| UC-07 | ดู/ยกเลิกคำสั่งซื้อ | Customer | — |
| UC-08 | เขียน/แก้ไขรีวิว | Customer | — |
| UC-09 | จัดการที่อยู่จัดส่ง | Customer | — |
| UC-10 | ลืมรหัสผ่าน / เปลี่ยนรหัสผ่าน | Guest/Customer | include: ส่ง Email Verification |
| UC-11 | แชท AI (ลูกค้า) | Customer | connect: Gemini AI |
| UC-12 | ดูแดชบอร์ด / พยากรณ์ขาย | Admin | — |
| UC-13 | จัดการคำสั่งซื้อ | Admin | include: แจ้งเตือน Email/LINE |
| UC-14 | จัดการสินค้า/ผู้ใช้ | Admin | — |
| UC-15 | วิเคราะห์รีวิวด้วย AI | Admin | connect: Gemini AI |

---

## 3. USE CASE DESCRIPTIONS (Main Flow Step-by-Step)

### UC-01 สมัครสมาชิก (Register)

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Guest |
| Precondition | ยังไม่มีบัญชี |
| Postcondition | มีบัญชี (inactive) + ได้รับ email code 6 หลัก |
| Rate Limit | 3 ครั้ง / 300 วินาที |

**Main Flow:**
1. ผู้ใช้เข้า `/accounts/register/`
2. ระบบแสดงฟอร์ม (username, email, password1, password2)
3. ผู้ใช้กรอกข้อมูลและ submit
4. ระบบ validate: username/email ไม่ซ้ำ, password ตรงเงื่อนไข
5. ระบบสร้าง `User` (is_active=False) + `Profile` (auto จาก signal) + `EmailVerification` (code 6 หลัก)
6. ระบบส่งอีเมลยืนยันพร้อม code
7. Redirect ไปหน้า verify → ผู้ใช้กรอก code → `is_verified=True`, activate บัญชี

**Alternative Flow:** code หมดอายุ/ผิด → แจ้ง error, กด resend ได้ (`/accounts/resend-email/<user_id>/`)

---

### UC-02 เข้าสู่ระบบ (Login)

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Guest / Admin |
| Precondition | มีบัญชีแล้ว (active) |
| Postcondition | สร้าง session, redirect หน้าหลัก |
| Rate Limit | 10 ครั้ง / 60 วินาที |

**Main Flow:**
1. ผู้ใช้เข้า `/accounts/login/`
2. กรอก username + password → submit
3. ระบบตรวจ rate limit (IP-based, LocMemCache)
4. ระบบตรวจสอบ credential
5. สร้าง session → redirect ไปหน้าหลัก `/`
6. ถ้าเป็น staff สามารถเข้า `/admin-dashboard/*` ได้

**Alternative Flow:** credential ผิด / เกิน rate limit → แสดง error พร้อมเวลารอ

---

### UC-03 ค้นหา/เรียกดูสินค้า (Browse & Search)

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Guest |
| Precondition | ไม่ต้อง login |
| Postcondition | ผู้ใช้เห็นสินค้าที่ต้องการ |

**Main Flow:**
1. ผู้ใช้เข้าหน้าแรก `/` → เห็นสินค้า featured, ยอดนิยม, ล่าสุด และหมวดหมู่
2. ผู้ใช้เข้า `/products/` → รายการสินค้าทั้งหมด (paginate 12/หน้า)
3. ผู้ใช้พิมพ์ค้นหา → ระบบ `search_products()` ค้น 4 ระดับ: exact > token > normalized > fuzzy (ภาษาไทย)
4. autocomplete suggestions ผ่าน `/products/suggest/` (JSON)
5. ผู้ใช้ filter ตาม category / sort (ล่าสุด, ราคา, ยอดนิยม)
6. ผู้ใช้คลิกสินค้า → `/products/<size>/` (เช่น `/products/10/` = แป้ง 10 นิ้ว); URL slug เดิม redirect อัตโนมัติ
7. ระบบแสดงรายละเอียด + รีวิว (คะแนนเฉลี่ย) + สินค้าแนะนำ (collaborative filtering จาก OrderItem co-occurrence)

---

### UC-04 จัดการตะกร้าสินค้า (Manage Cart)

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Guest |
| Precondition | ไม่ต้อง login (Cart ผูกกับ session_id) |
| Postcondition | CartItem อัปเดต, UI สรุปยอด realtime |

**Main Flow (เพิ่มสินค้า):**
1. ผู้ใช้กด "เพิ่มลงตะกร้า" พร้อมเลือก quantity และ with_box (กล่อง)
2. AJAX POST → `/add-to-cart-ajax/<product_id>/`
3. ระบบ `get_cart(request)` หาหรือสร้าง Cart จาก session_id
4. เพิ่ม `CartItem` (ถ้า product ซ้ำใน cart → เพิ่ม quantity; unique_together cart+product)
5. คำนวณ subtotal = price × qty + box_fee(5฿ × qty ถ้า with_box)
6. Return JSON {success, cart_count, items} → อัปเดต badge ตะกร้า + mini cart

**Sub-flows (AJAX ทั้งหมด):**
- เพิ่ม +1: POST `/cart/increase-ajax/<item_id>/`
- ลด -1: POST `/cart/decrease-ajax/<item_id>/` (qty=0 → ลบ item)
- ลบ: POST `/cart/remove-ajax/<item_id>/`
- toggle กล่อง (+5฿/ชิ้น): POST `/cart/toggle-box-ajax/<item_id>/`
- mini cart: GET `/cart/mini-api/` (5 รายการแรก), count: GET `/cart/count/`

---

### UC-05 สั่งซื้อสินค้า (Checkout) ⭐

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Customer |
| Precondition | login แล้ว, cart มี ≥1 item |
| Postcondition | สร้าง Order (pending) + OrderItems + OrderLog, cart ว่าง, แอดมินได้รับแจ้งเตือน |

**Main Flow:**
1. ผู้ใช้กด "ชำระเงิน" → GET `/checkout/` (ต้อง login)
2. ระบบแสดงฟอร์ม: ที่อยู่ (เลือกจาก Address หรือกรอกใหม่), วิธีชำระเงิน, ช่องคูปอง, สรุปยอด
3. ผู้ใช้เลือกที่อยู่ (validate province กับ THAI_PROVINCES)
4. (Optional) ผู้ใช้กรอกรหัสคูปอง → AJAX POST `/checkout/validate-coupon/` → ตรวจ `Coupon.is_valid()` (active, ช่วงวันที่, usage_limit, min_order) → return ส่วนลด
5. ระบบ `calculate_shipping(total_quantity, province="")` → ค่าส่งตามจำนวนถาดรวมทั้งออเดอร์ (1–10 = 75฿, 11–29 = 95฿, 30–49 = 120฿, ≥50 ถาด = ฟรี) — `province` รับไว้เพื่อเข้ากันได้กับ caller เดิมแต่ไม่มีผลต่อราคา
6. สรุปยอด: total = subtotal + shipping_fee − discount_amount
7. ผู้ใช้เลือก payment_method: promptpay / cod / pickup
8. ถ้า pickup → ต้องเลือกเวลา ≥15:00 น.
9. Submit → ระบบสร้าง `Order` + `OrderItem` แต่ละชิ้น (snapshot price, box_fee) + `OrderLog`(→pending)
10. `calculate_queue_date()`: สั่งก่อน 10:00 = ผลิตวันนี้, หลัง 10:00 = ผลิตพรุ่งนี้
11. ล้างตะกร้า, เพิ่ม used_count คูปอง
12. ส่ง LINE + Email แจ้งแอดมินมีออเดอร์ใหม่
13. Redirect `/checkout/success/<order_id>/` → แสดง QR PromptPay (generate จากเบอร์ + ยอดเงิน)

**Alternative Flows:** คูปอง invalid → แจ้ง error ไม่หักส่วนลด · pickup เวลา <15:00 → reject

---

### UC-06 ชำระเงิน PromptPay + อัปโหลดสลิป (OCR Auto-verify) ⭐

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Customer, External: EasyOCR |
| Precondition | Order status=pending, payment=promptpay |
| Postcondition | สลิปผ่าน → status=paid, paid_at บันทึก, แจ้งเตือนลูกค้า+แอดมิน |

**Main Flow:**
1. ลูกค้าเข้า order detail → กด "แจ้งชำระเงิน"
2. เลือกไฟล์รูปสลิป → POST `/my-orders/<pk>/notify-payment/`
3. ระบบบันทึกไฟล์ที่ `media/slips/`
4. ระบบคำนวณ SHA256 hash → เช็ค slip_hash ซ้ำกับออเดอร์อื่น (กันสลิปเก่า)
5. OCR อ่านข้อความจากสลิป (EasyOCR)
6. ตรวจ 4 เงื่อนไข:
   - hash ไม่ซ้ำ
   - มี keyword ธนาคาร/PromptPay
   - จำนวนเงินตรงกับ total_price (±1฿)
   - วันที่บนสลิป = วันนี้ หรือเมื่อวาน
7. ผ่านทั้งหมด → auto set `status="paid"` + `paid_at=now()` + `slip_verified_at`
8. ส่ง LINE + Email แจ้งลูกค้า "ชำระเงินสำเร็จ"

**Alternative Flow:** ตรวจไม่ผ่านข้อใด → คง status=pending, แจ้งเหตุผลให้ลูกค้า (รอแอดมินตรวจ manual)

---

### UC-07 ดู/ยกเลิกคำสั่งซื้อ

**Main Flow (ดู):**
1. ลูกค้าเข้า `/my-orders/` → รายการออเดอร์ทั้งหมดพร้อม status
2. คลิกออเดอร์ → `/my-orders/<pk>/` → รายละเอียด, timeline, tracking number/link, แก้ที่อยู่ได้ (POST)
3. ดู invoice ได้ที่ `/my-orders/<pk>/invoice/`

**Main Flow (ยกเลิก):**
1. กด "ยกเลิกคำสั่งซื้อ" → POST `/my-orders/<pk>/cancel/`
2. ระบบเช็ค status == pending เท่านั้น
3. Set status=cancelled + สร้าง OrderLog
4. ส่ง LINE + Email แจ้งลูกค้าและแอดมิน

---

### UC-08 เขียน/แก้ไขรีวิว

| รายการ | รายละเอียด |
|--------|-----------|
| Precondition | login, unique_together (user, product) = 1 คน 1 รีวิว/สินค้า |

**Main Flow:**
1. ลูกค้าเข้าหน้าสินค้า → ส่วนรีวิว
2. เลือก rating 1–5 + พิมพ์ comment → submit (POST ที่ product_detail)
3. ระบบ `Review.objects.update_or_create(user, product)` → แก้ไขได้ไม่จำกัด, **ลูกค้าลบเองไม่ได้** (admin ลบได้)
4. หน้าเว็บอัปเดตคะแนนเฉลี่ยทันที

---

### UC-09 จัดการที่อยู่จัดส่ง

**Main Flow:**
1. เข้า `/accounts/addresses/` → list addresses
2. เพิ่ม: `/accounts/addresses/create/` → กรอก name, phone, province/district/subdistrict (select cascade ผ่าน API `/accounts/api/districts/`), postal_code, detail, lat/lng (Leaflet), is_default
3. บันทึก → ถ้า is_default=True → clear default อื่นของ user นี้
4. แก้ไข / ลบ (POST) / ตั้ง default (POST) ได้

---

### UC-10 ลืมรหัสผ่าน / เปลี่ยนรหัสผ่าน (Code-based)

**Reset (ไม่ login):** request (3/300s) → รับ email code → verify (10/300s) → ตั้งรหัสใหม่ (5/300s)
**Change (login แล้ว):** request → verify → confirm (rate limit เดียวกัน)

**Main Flow (reset):**
1. `/accounts/password-reset-request/` → กรอก email → ส่ง code 6 หลัก (เก็บ session state)
2. `/accounts/password-reset-verify/` → กรอก code
3. `/accounts/password-reset-change/` → ตั้ง password ใหม่ ×2 → บันทึก → ไป login

---

### UC-11 แชท AI ลูกค้า (Gemini 2.5 Flash)

**Main Flow:**
1. ลูกค้า (login) เปิด chat widget → โหลด history จาก sessionStorage
2. พิมพ์ข้อความ → POST `/ai/chat/` (JSON)
3. Backend ประกอบ prompt: system prompt (~240 tokens: เมนู, คูปอง active, อัตราค่าส่งตามจำนวนถาด, คู่มือใช้แป้ง) + history 3 รอบสนทนาล่าสุด + message
4. เรียก Gemini API (max_tokens=300)
5. Feature เสริม: parse intent — ดึงสถานะออเดอร์จากเลข ID/เบอร์โทร/tracking, **auto add-to-cart** ถ้าลูกค้าพิมพ์สั่งสินค้า
6. ส่ง JSON reply กลับ → แสดงใน widget + save sessionStorage
7. Quick actions: แนะนำสินค้า / คูปอง / คู่มือการใช้แป้ง · มีปุ่มล้างแชท

---

### UC-12 ดูแดชบอร์ด / พยากรณ์ขาย (Admin)

**Main Flow:**
1. Admin เข้า `/admin-dashboard/` (`@staff_member_required`)
2. ระบบแสดง: ยอดขายวันนี้/เดือน/ปี, ออเดอร์รอดำเนินการ, จำนวนลูกค้า
3. กราฟ: รายวัน (7d), รายเดือน (12m), รายปี (5y), สัดส่วน status — custom date range ผ่าน `/admin-dashboard/chart-data/`
4. Production summary: `/admin-dashboard/production/` (สรุปการผลิตตาม queue_date)
5. Forecast dashboard: `/admin-dashboard/forecast/` → moving average + exponential smoothing + day-of-week factor → พยากรณ์ยอดขายและสรุปการผลิตจากข้อมูลออเดอร์และสินค้า

---

### UC-13 จัดการคำสั่งซื้อ (Admin)

**Main Flow:**
1. `/admin-dashboard/orders/` → list + filter status + search + paginate 20/หน้า
2. คลิกออเดอร์ → detail พร้อมสลิป, logs
3. Update status: เลือก status ใหม่ + tracking_number + carrier + queue_date → POST update-status
4. ทุกครั้งที่เปลี่ยน status: สร้าง OrderLog (from/to/note) + ส่ง LINE + Email แจ้งลูกค้า (พร้อม tracking URL ตาม carrier)
5. Export CSV: `/admin-dashboard/orders/export/` (filename `orders_YYYY-MM-DD.csv`) · Delete order (POST)

**Status flow:** pending → paid → shipping → completed (cancel ได้เฉพาะจาก pending)

---

### UC-14 จัดการสินค้า / ผู้ใช้ (Admin)

**Product:** CRUD ที่ `/admin-dashboard/products/*` → กรอก name, size (นิ้ว 3–12), price, description, image → ระบบ auto slug + auto thumbnail (PIL)
**User management:** `/admin-dashboard/users/*` → search, detail, toggle active, delete

หมายเหตุ: หมวดหมู่ไม่แสดงแล้วตามคำสั่งก่อนหน้าของเจ้าของร้าน (ข้อมูลใน DB ยังอยู่)

---

### UC-15 วิเคราะห์รีวิวด้วย AI (Admin)

**Main Flow:**
1. Admin เข้า `/admin-dashboard/review-analysis/`
2. ระบบ query รีวิวทั้งหมด + สถิติ rating distribution
3. กดวิเคราะห์ → ส่งรีวิวไป Gemini → sentiment analysis (positive/negative/neutral + สรุปประเด็น)
4. แสดงผล + ปุ่มลบรีวิวรายชิ้น (POST `/admin-dashboard/reviews/<pk>/delete/`)

---

## 4. ER DIAGRAM — ENTITIES & RELATIONSHIPS

### Entities (fields สำคัญ)

```
auth_user            : id PK, username UQ, email, password, is_staff, is_active, date_joined
profile              : id PK, user_id FK UQ→auth_user, notification_email, email_enabled, phone, line_user_id, line_enabled
email_verification   : id PK, user_id FK UQ→auth_user, email, code(6), is_verified, created_at
address              : id PK, user_id FK→auth_user, name, phone, province, district, subdistrict, postal_code, detail, is_default, lat, lng, created_at

category             : id PK, name, icon, order
product              : id PK, category_id FK→category (SET_NULL), name, slug UQ, size(นิ้ว), description, image, thumbnail, price, is_active, is_featured, created_at

cart                 : id PK, session_id UQ, created_at
cart_item            : id PK, cart_id FK→cart, product_id FK→product, quantity, with_box, created_at  [UQ(cart,product)]

coupon               : id PK, code UQ, discount_type(percent|fixed), discount_amount, min_order, valid_from, valid_until, usage_limit, used_count, is_active

order                : id PK, user_id FK→auth_user NULL, customer_name, customer_phone, customer_address,
                       total_price, status(pending|paid|shipping|completed|cancelled),
                       payment_method(promptpay|cod|pickup), pickup_time, queue_date,
                       coupon_code, discount_amount, shipping_fee,
                       payment_slip, slip_hash(64), slip_verified_at, paid_at,
                       tracking_number, carrier, created_at
order_item           : id PK, order_id FK→order, product_id FK→product, quantity, with_box, box_fee, price
order_log            : id PK, order_id FK→order, status_from, status_to, note, created_at

review               : id PK, user_id FK→auth_user, product_id FK→product, rating(1–5), comment, created_at  [UQ(user,product)]

# ตารางที่ถูกถอดออกจาก UI/AI ยังอยู่ใน DB เพื่อความเข้ากันได้ แต่ไม่มีทางเข้าถึงผ่านแอป (ดู context.md)
```

### Relationships

```
auth_user        ||──o|    profile             (1 : 1)
auth_user        ||──o|    email_verification  (1 : 1)
auth_user        ||──o{    address             (1 : N)
auth_user        ||──o{    order               (1 : N, FK nullable)
auth_user        ||──o{    review              (1 : N)
category         ||──o{    product             (1 : N, on_delete SET_NULL)
product          ||──o{    cart_item           (1 : N)
product          ||──o{    order_item          (1 : N)
product          ||──o{    review              (1 : N)
cart             ||──o{    cart_item           (1 : N)
order            ||──o{    order_item          (1 : N)
order            ||──o{    order_log           (1 : N)
coupon           ──┐       (ไม่มี FK — Order อ้างด้วย coupon_code string)
```

### Mermaid erDiagram (ให้ AI render ได้ทันที)

```mermaid
erDiagram
    AUTH_USER ||--o| PROFILE : has
    AUTH_USER ||--o| EMAIL_VERIFICATION : has
    AUTH_USER ||--o{ ADDRESS : owns
    AUTH_USER ||--o{ ORDER : places
    AUTH_USER ||--o{ REVIEW : writes
    CATEGORY ||--o{ PRODUCT : contains
    PRODUCT ||--o{ CART_ITEM : "in carts"
    PRODUCT ||--o{ ORDER_ITEM : ordered
    PRODUCT ||--o{ REVIEW : reviewed
    CART ||--o{ CART_ITEM : contains
    ORDER ||--o{ ORDER_ITEM : includes
    ORDER ||--o{ ORDER_LOG : tracks

    AUTH_USER {
        int id PK
        string username UK
        string email
        bool is_staff
        bool is_active
    }
    PROFILE {
        int id PK
        int user_id FK
        string phone
        bool email_enabled
        bool line_enabled
    }
    ADDRESS {
        int id PK
        int user_id FK
        string name
        string phone
        string province
        string district
        string detail
        bool is_default
        float lat
        float lng
    }
    CATEGORY {
        int id PK
        string name
        string icon
        int order
    }
    PRODUCT {
        int id PK
        int category_id FK
        string name
        string slug UK
        int size
        decimal price
        bool is_featured
    }
    CART {
        int id PK
        string session_id UK
    }
    CART_ITEM {
        int id PK
        int cart_id FK
        int product_id FK
        int quantity
        bool with_box
    }
    COUPON {
        int id PK
        string code UK
        string discount_type
        decimal discount_amount
        date valid_until
        int used_count
    }
    ORDER {
        int id PK
        int user_id FK
        string status
        string payment_method
        decimal total_price
        decimal shipping_fee
        decimal discount_amount
        string coupon_code
        string tracking_number
        string carrier
    }
    ORDER_ITEM {
        int id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal price
        decimal box_fee
    }
    ORDER_LOG {
        int id PK
        int order_id FK
        string status_from
        string status_to
        string note
    }
    REVIEW {
        int id PK
        int user_id FK
        int product_id FK
        int rating
        text comment
    }
```

### PlantUML ER (ทางเลือก)

```plantuml
@startuml
entity auth_user { * id : int <<PK>> -- username : string <<UK>> -- is_staff : bool }
entity profile { * id : int <<PK>> -- # user_id : int <<FK,UQ>> }
entity address { * id : int <<PK>> -- # user_id : int <<FK>> }
entity order { * id : int <<PK>> -- # user_id : int <<FK,nullable>> -- status -- total_price }
entity order_item { * id : int <<PK>> -- # order_id <<FK>> -- # product_id <<FK>> }
entity product { * id : int <<PK>> -- # category_id <<FK,nullable>> -- slug <<UK>> -- size -- price }
entity category { * id : int <<PK>> }
entity cart { * id : int <<PK>> -- session_id <<UK>> }
entity cart_item { * id : int <<PK>> -- # cart_id <<FK>> -- # product_id <<FK>> }
entity review { * id : int <<PK>> -- # user_id <<FK>> -- # product_id <<FK>> }
entity order_log { * id : int <<PK>> -- # order_id <<FK>> }

auth_user ||--o| profile
auth_user ||--o{ address
auth_user ||--o{ order
auth_user ||--o{ review
category ||--o{ product
product ||--o{ cart_item
product ||--o{ order_item
product ||--o{ review
cart ||--o{ cart_item
order ||--o{ order_item
order ||--o{ order_log
@enduml
```

---

## 5. PLANTUML USE CASE DIAGRAM (ให้ AI render)

```plantuml
@startuml
left to right direction
actor "Guest" as G
actor "Customer" as C
actor "Admin" as A
rectangle "Amazing Pizza System" {
  usecase "UC01 สมัครสมาชิก" as UC01
  usecase "UC02 เข้าสู่ระบบ" as UC02
  usecase "UC03 ค้นหา/ดูสินค้า" as UC03
  usecase "UC04 จัดการตะกร้า" as UC04
  usecase "UC05 Checkout" as UC05
  usecase "UC06 อัปโหลดสลิป+OCR" as UC06
  usecase "UC07 ดู/ยกเลิกออเดอร์" as UC07
  usecase "UC08 เขียนรีวิว" as UC08
  usecase "UC09 จัดการที่อยู่" as UC09
  usecase "UC10 ลืม/เปลี่ยนรหัสผ่าน" as UC10
  usecase "UC11 แชท AI ลูกค้า" as UC11
  usecase "UC12 Dashboard/Forecast" as UC12
  usecase "UC13 จัดการออเดอร์" as UC13
  usecase "UC14 จัดการสินค้า/ผู้ใช้" as UC14
  usecase "UC15 วิเคราะห์รีวิว AI" as UC15
}
G --> UC01
G --> UC03
G --> UC04
C --> UC02
C --> UC05
C --> UC06
C --> UC07
C --> UC08
C --> UC09
C --> UC11
A --> UC02
A --> UC12
A --> UC13
A --> UC14
A --> UC15
UC05 ..> UC06 : <<include>>
@enduml
```
