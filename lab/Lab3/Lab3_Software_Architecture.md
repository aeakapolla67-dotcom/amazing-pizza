# Lab 3: การวิเคราะห์และออกแบบสถาปัตยกรรมซอฟต์แวร์

**รายวิชา:** 1145 102 วิศวกรรมซอฟต์แวร์ (Software Engineering)

**โครงการ:** Amazing Pizza — ระบบสั่งซื้อแป้งพิซซ่าสำเร็จรูปออนไลน์ พร้อมตรวจสลิปโอนเงินอัตโนมัติด้วย OCR, แชทบอท AI และแจ้งเตือนผ่าน LINE / Email

> **หมายเหตุฉบับแก้ไข:** เอกสารนี้ปรับข้อมูลจากโจทย์ SmartDent (คลินิกทันตกรรม) ให้ตรงกับโปรเจกต์ Amazing Pizza ที่พัฒนาจริงใน Lab 1 (Project Charter, Use Case/ER) และ Lab 2 (Requirements Engineering, 21 User Stories) ทุกตาราง ภาพ และสัญญา API ถูกเขียนใหม่ให้สอดคล้องกับสถาปัตยกรรมจริงของระบบ

---

## 1. บทนำและกรอบแนวคิดการเฉลย

เอกสารนี้จัดทำขึ้นโดยอ้างอิงหลักการออกแบบสถาปัตยกรรมซอฟต์แวร์ของ Ian Sommerville (Software Engineering 10th Edition Chapter 6) โดยประยุกต์ใช้โจทย์สถานการณ์ **Amazing Pizza** จาก Lab 1 และ Lab 2 เพื่อเน้นการแสดงเหตุผลเชิงวิศวกรรม (Engineering Rationale) การประเมินข้อประนีประนอม (Trade-offs) และการจัดทำข้อกำหนดทางเทคนิคที่สามารถนำไปพัฒนาซอฟต์แวร์จริงได้

ข้อมูลอ้างอิงหลัก: `ProjectCharter.md`, `USECASE_ER_SPEC.md`, `Lab2_Requirements_Engineering.md`, `context.md`

---

## 2. งานที่ 1: การวิเคราะห์และตัดสินใจเชิงสถาปัตยกรรม

### 2.1 การวิเคราะห์ข้อประนีประนอม (Trade-off Analysis: Security vs. Performance)

**โจทย์ประเด็นขัดแย้ง:** ความต้องการด้าน Security (การปกป้องข้อมูลส่วนบุคคลของลูกค้า — เบอร์โทร ที่อยู่จัดส่ง และรูปสลิปโอนเงิน — ตาม PDPA) ขัดแย้งกับ Performance (การค้นหาสินค้าภาษาไทยและเพิ่มลงตะกร้าภายใน 3 วินาที ตาม US-05/US-07 และการบันทึกออเดอร์ให้เสร็จภายใน 2 นาที ตามวัตถุประสงค์ข้อ 1)

**แนวทางแก้ปัญหาเชิงสถาปัตยกรรม**

**1. Layered Security & Session/RBAC-Based Auth**

- ใช้ **Django Session Authentication** ร่วมกับ **django-allauth (Google OAuth)** และ **RBAC** ผ่าน `staff_member_required` สำหรับพื้นที่ผู้ดูแล ไม่เลือก JWT เพราะโปรเจกต์เป็นร้านเดี่ยว (Individual Project) ที่ใช้สถาปัตยกรรม MVT อยู่แล้ว — JWT จะเพิ่มภาระเรื่องการ revoke token และการจัดการ CSRF โดยไม่ได้เพิ่มประโยชน์ด้านสเกล
- ตรวจสอบสิทธิ์ที่ **Application Layer** ด้วยการกรองข้อมูลผ่าน `request.user` ทุกครั้ง (หลักการเดียวกับที่ใช้แก้ IDOR ใน AI chat) จึงไม่ต้อง Query ข้อมูลซ้ำซ้อนหลายรอบ
- แยกสิทธิ์ตามบทบาทชัดเจน: **Guest** ดูสินค้า/ใส่ตะกร้าได้ · **Customer** เห็นเฉพาะออเดอร์และที่อยู่ของตนเอง · **Admin (staff)** เข้าถึง Dashboard และข้อมูลทั้งร้านได้
- Cookie ถูกตั้ง `HttpOnly` + `SameSite=Lax`, ทุก endpoint ที่เปลี่ยนแปลงข้อมูลใช้ **POST + CSRF Token**, มี **Rate Limiting** ทั้งแบบนับจำนวนคำขอและ minimum interval (Laravel-style decorator ใน `products/rate_limit.py`) และมี Prompt-Injection Defense ใน AI ทั้ง 3 ฟีเจอร์
- ข้อมูลสลิปถูกเก็บตามหลัก **Data Minimization**: ลบไฟล์รูปของออเดอร์ที่จบแล้วหลัง 30 วัน (`cleanup_old_slips`) แต่ยังเก็บข้อมูลออเดอร์ตามRequirementทางธุรกิจ

**2. Presigned URL & Object Storage Architecture**

- จัดเก็บรูปสลิปและรูปสินค้าขนาดใหญ่บน **Cloud Object Storage (Amazon S3)** ในรูปแบบ production target (ปัจจุบันระหว่างพัฒนาใช้ `media/slips/` และ `media/products/` พร้อม cleanup command — ออกแบบ S3 ไว้เพื่อรองรับการ deploy จริง)
- Backend ออกเฉพาะ **Temporary Presigned URL อายุ 15 นาที** ให้ Frontend จึงดึงภาพจาก CDN ได้โดยตรงโดยไม่เปิดเผย object key ถาวร
- **Relational Database เก็บเฉพาะ string `s3_object_key`** ไม่เก็บไบต์ของภาพ → Query ข้อมูลออเดอร์/สินค้าใช้เวลาน้อยกว่า 500ms และไฟล์ภาพโหลดแยกต่างหากผ่าน CDN
- ผลลัพธ์: ตอบสนองการค้นหา US-05 ได้เร็วขึ้น ขณะที่ข้อมูลที่ละเอียดอ่อนยังอยู่ภายใต้นโยบาย PDPA และมี audit trail จาก reason code ของ OCR

**3. Query & Cache Optimization (เพิ่มเติมจากต้นฉบับ)**

- ใช้ `LocMemCache` สำหรับ rate limiting เพื่อไม่ให้ Redis เป็น dependency เพิ่ม
- สร้าง index บนคีย์ที่ค้นหาบ่อย: `Product.slug`, `Order.request_token` (unique ร่วมกับ user), `slip_hash` (SHA256), `bank_reference`
- ใช้ `select_related` / `prefetch_related` ในหน้า order detail และ dashboard เพื่อลด N+1 query
- วัด latency จริงของ AI แล้วเลือก `gemini-3.1-flash-lite` (token แรก 1.4–2.2 วิ) พร้อม streaming SSE ให้ผู้ใช้เห็นคำตอบทีละส่วน แทนการรอคำตอบก้อนเดียว

---

### 2.2 การเลือกรูปแบบสถาปัตยกรรม

เลือก **3-Tier Layered Architecture** เพราะเหมาะสมที่สุดสำหรับ **Amazing Pizza** (ร้านค้าออนไลน์ขนาดเล็ก งานเดี่ยว ดูแลโดยนักพัฒนา 1 คน แต่ออกแบบให้แยกชั้นชัดเจนสำหรับการส่งมอบและขยายภายหลัง)

| มิติเปรียบเทียบ | Monolithic | **3-Tier Layered** | Microservices |
|---|---|---|---|
| ความเหมาะสมกับสเกล | เริ่มต้นง่าย แต่โค้ดพันกันเมื่อเพิ่มฟีเจอร์ (AI + OCR + Notify) | **เหมาะสมที่สุด — แยก Presentation / Application / Data ชัดเจน ดูแลได้โดยคนเดียว** | ซับซ้อนเกินไปสำหรับร้านเดียว — ต้องจัดการ service audit, config, deploy หลายตัว |
| Separation of Concerns | ต่ำ (template ปน business logic) | **สูง — แยก 3 ชั้น + แยก external service adapter** | สูงมาก |
| Maintainability | ยากเมื่อเพิ่มฟีเจอร์ เช่น เปลี่ยนกฎค่าส่ง | **ง่ายต่อการเปลี่ยนแปลง — แก้ `products/shipping.py` จุดเดียว** | ซับซ้อนในการจัดการ และ debugging ข้าม service |
| Parallel Development | เกิด Conflict สูง | **Frontend (template/JS) และ Backend (view/service) ทำงานขนานผ่าน JSON/AJAX endpoint ได้** | ทำได้ดี แต่มี DevOps Overhead สูงเกินความจำเป็น |
| ความเข้ากันกับ Stack จริง | Django MVT อาจกลายเป็น monolith หากไม่แยก service | **Django templates (ชั้นนำเสนอ) + Django views/services (ชั้นแอป) + PostgreSQL/S3 (ชั้นข้อมูล)** | ต้องแยกเป็น service หลายตัว └── ใช้โควตา/ทรัพยากรเกิน |

**เหตุผลสรุป:** ระบบมี requirement หลัก 21 story แต่ผู้พัฒนา 1 คน และต้องส่งภายใน 18 สัปดาห์ → 3-Tier ให้ประโยชน์ด้าน Separation of Concerns โดยไม่ต้องจ่ายต้นทุน DevOps ของ Microservices

---

## 3. งานที่ 2: การออกแบบสถาปัตยกรรมแบบแบ่งชั้น

### 3.1 Presentation Layer (Client-Side)

**เทคโนโลยี:** Django Templates, Bootstrap 5.3, HTML/CSS/JavaScript (Fetch API + Server-Sent Events), Leaflet.js

หน้าที่:

- รับข้อมูลจากผู้ใช้ผ่านฟอร์มสมัครสมาชิก / เข้าสู่ระบบ / ลงทะเบียนที่อยู่ และฟอร์มจองออเดอร์ (Checkout)
- จัดการ UI/UX หน้าแรก, ตารางสินค้า 8 ขนาด, แถบโปรโมชั่น, ตะกร้าแบบลอย (floating cart) และตารางคิวผลิต
- หน้าแสดงรายละเอียดสินค้า `/products/<size>/` พร้อมรีวิว/คะแนนดาว และ Client-side Validation ก่อนส่งฟอร์ม
- เรียกใช้ข้อมูลจาก Backend ผ่าน AJAX (`/cart/add/`, `/validate-coupon/`) และ SSE (`/ai/chat/`) แสดงผลเป็นตาราง/การ์ด/แชทแบบ stream
- จัดการ State ภายในแอป เช่น sessionStorage ของประวัติแชท, ปุ่มล็อกหลังกดยืนยันคำสั่งซื้อ, Loading state และ Design System (แดง #C9252D / ดำ #252525 / ครีม #FFF9F0 / เหลือง #F6C445)
- รองรับ Responsive 4 breakpoints และเข้าถึงแผนที่ร้านผ่าน Leaflet.js

### 3.2 Application Layer (Server-Side)

**เทคโนโลยี:** Django 5.2.15, Python 3.11, TypeScript ไม่ได้ใช้ (ปรับจากต้นฉบับ)

หน้าที่และโมดูลหลัก:

- **Auth & Access Control Middleware:** ตรวจสอบ session/Google OAuth, rate-limit login/register, ยืนยันอีเมล 6 หลัก, reset/change password และตอบสิทธิ์ตาม role (Guest/Customer/Admin)
- **Catalog Service:** `search_products()` สำหรับค้นหาภาษาไทยอัจฉริยะ, auto-slug, หน้า `/products/<size>/`, รีวิว 1 คนต่อ 1 สินค้า และ collaborative filtering
- **Cart & Checkout Service:** ตะกร้าใน session, AJAX เพิ่ม/ลบ/เปลี่ยนจำนวนและตัวเลือกกล่อง, `Coupon.calculate_discount()` เป็นแหล่งคำนวณเดียว, `SHIPPING_TIERS` ตามจำนวนถาด (1–10: 75฿ / 11–29: 95฿ / 30–49: 120฿ / ≥50 ฟรี) และ **Idempotency** ด้วย `request_token` + `transaction.atomic()` กัน Order ซ้ำ
- **Order Service:** เปลี่ยนสถานะ `pending → paid → shipping → completed`, ยกเลิกออเดอร์, ใบเสร็จ, คิวผลิตตามเวลาสั่ง (ก่อน 09:00 ผลิตวันนี้ / หลัง 09:00 ผลิตพรุ่งนี้) และ tracking 7 ผู้ขนส่ง
- **Payment Verification Service:** EasyOCR ตรวจ 4 ชั้น (SHA256 กันสลิปซ้ำ, คีย์เวิร์ดธนาคาร/PromptPay, จำนวนเงิน ±1 บาท, วันที่สลิป) + reason code + กัน race condition ด้วยตาราง `PaymentVerification` / `SlipEvidence`
- **Notification Service:** `run_in_background()` ส่งอีเมลยืนยันออเดอร์ผ่าน bounded ThreadPool หลัง `transaction.on_commit()` และ LINE Messaging API ทุกครั้งที่สถานะเปลี่ยน
- **AI Service:** `products/_ai_client.py` เป็นจุดเดียวที่ติดต่อ Gemini ผ่าน OpenAI-compatible endpoint (streaming SSE, fallback key, watchdog 100 วินาที, reasoning_effort=minimal) + rate limit per-user + prompt-injection defense
- **Admin Service:** `staff_member_required` สำหรับ Dashboard กราฟยอดขาย, จัดการออเดอร์/เลขพัสดุ/CSV export, CRUD สินค้า/ผู้ใช้, สรุปการผลิต และวิเคราะห์รีวิว

### 3.3 Data Layer (Database & Storage)

**เทคโนโลยี:** PostgreSQL + Amazon S3 (production target) / `media/` (development)

- **Relational Database:** เก็บข้อมูลที่มีความสัมพันธ์กัน ได้แก่ `users`, `profiles`, `addresses`, `products`, `carts`, `cart_items`, `orders`, `order_items`, `order_logs`, `reviews`, `coupons`, `payment_verifications`, `slip_evidences` โดยใช้ **ACID Compliance** — สำคัญที่สุดคือ `transaction.atomic()` ตอนสร้างออเดอร์และ `UniqueConstraint(user, request_token)` กันการจ่ายซ้ำ
- **Object Storage:** เก็บรูปสลิปและรูปสินค้าไว้นอก Database แล้วเก็บ `s3_object_key` (หรือ path ใน `media/`) ไว้ในตารางแทน พร้อมนโยบายลบสลิปเก่า 30 วัน

### 3.4 External Services Integration

**เทคโนโลยี:** LINE Messaging API, SMTP Gmail, Google Gemini API, Google OAuth, EasyOCR (โมเดลในเครื่อง)

- ส่งข้อความแจ้งเตือน/status ไปยัง LINE ของลูกค้าและแอดมิน (Push Notification) โดยรับคำสั่งจาก Application Layer
- ส่งอีเมลยืนยันออเดอร์/รหัสยืนยันตัวตนผ่าน SMTP (มี `EMAIL_TIMEOUT=5` กัน SMTP ค้างหน้า checkout)
- เรียก Gemini สำหรับแชทลูกค้า/แอดมินและวิเคราะห์รีวิว (แยก key ตามบทบาท)
- Google OAuth ใช้สำหรับเข้าสู่ระบบด้วย Google (auto-connect กับบัญชีเดิมที่อีเมลตรงกัน)
- EasyOCR ใช้ตรวจสลิปในเครื่อง ไม่ต้องพึ่งบริการภายนอกแบบเสียเงิน (มี `slipok.py` เก็บไว้เป็นทางเลือกแต่ยังไม่ได้เรียกใช้)

---

## 4. งานที่ 3: แผนภาพสถาปัตยกรรมหลายมุมมอง (Multi-View Diagrams)

### 4.1 Logical View: Component Diagram

โครงสร้างโมดูลหลักประกอบด้วย:

- **Auth & Access Control Module** (session + Google OAuth + RBAC + rate limit)
- **Product Catalog & Search Module** (8 ขนาด, ค้นหาไทย, รีวิว, แนะนำสินค้า)
- **Cart & Checkout Module** (AJAX, คูปอง, ค่าส่งตามถาด, idempotency)
- **Order & Payment Verification Module** (status flow, OCR 4 ชั้น, ใบเสร็จ, tracking)
- **Notification Service Module** (LINE + Email background job)
- **AI Assistant Module** (customer chat, admin chat, review analysis)
- **Admin Dashboard Module** (กราฟ, CRUD, CSV, production summary)

ทุกโมดูลเชื่อมต่อกับ **PostgreSQL** และ **Object Storage (S3 / media/)** ส่วน AI, LINE, SMTP และ Google OAuth เป็น external service ที่เรียกผ่าน adapter

```mermaid
graph LR
  UI[Presentation: Django Templates + Bootstrap + JS/SSE] --> APP[Application: Django Views/Services]
  APP --> AUTH[Auth & RBAC]
  APP --> CAT[Catalog & Search]
  APP --> CART[Cart & Checkout]
  APP --> ORD[Order & OCR Verify]
  APP --> NOTI[Notification]
  APP --> AI[AI Assistant]
  APP --> ADM[Admin Dashboard]
  APP --> DB[(PostgreSQL)]
  APP --> S3[(S3 / media: รูปสินค้า + สลิป)]
  NOTI --> LINE[LINE Messaging API]
  NOTI --> MAIL[SMTP Gmail]
  AI --> GEM[Google Gemini API]
  AUTH --> GOOGLE[Google OAuth]
```

### 4.2 Process View: Dynamic Sequence Diagram

ลำดับการโต้ตอบเมื่อ**ลูกค้ากดยืนยันคำสั่งซื้อ** (กรณีปกติ) และอัปโหลดสลิปในภายหลัง:

1. ลูกค้ากดปุ่ม “ยืนยันคำสั่งซื้อ” บนหน้า Checkout (Django template + JavaScript)
2. Frontend ส่ง `POST /checkout/` พร้อม **session cookie, CSRF token และ hidden `request_token`**
3. Django middleware ตรวจสอบ session/CSRF และ rate limit แล้วส่งต่อให้ `checkout()`
4. `checkout()` เรียก `Coupon.calculate_discount()` และคำนวณค่าตาม `SHIPPING_TIERS` จาก PostgreSQL
5. `checkout()` ค้นหา Order เดิมด้วย `user + request_token` (first-write-wins) — ถ้าเจอให้ redirect ไป Order เดิมทันที ไม่เรียกเก็บเพิ่ม
6. ถ้าไม่เจอ ระบบสร้าง Order + OrderItem ภายใน `transaction.atomic()` แล้ว INSERT ลง PostgreSQL
7. หลัง commit เรียก `transaction.on_commit()` → background thread ส่งอีเมลยืนยันออเดอร์ (ไม่ค้างหน้า checkout)
8. Express เดิมถูกแทนที่ด้วย Django ตอบ `302 Redirect` ไปหน้า Order Success พร้อม **PromptPay QR**
9. ภายหลังลูกค้าอัปโหลดสลิป → `POST /orders/<id>/notify-payment/` พร้อม CSRF → EasyOCR ตรวจ 4 ชั้น → อัปเดตสถานะเป็น `paid` → LINE + Email แจ้งเตือน
10. หน้า Order Detail แสดงสถานะใหม่และ reason code ผลตรวจสลิปให้ลูกค้า/แอดมินเห็น

```mermaid
sequenceDiagram
  participant C as ลูกค้า (Browser)
  participant V as CheckoutView (Django)
  participant D as PostgreSQL
  participant B as Background Email
  participant O as OCR Service
  participant L as LINE API

  C->>V: POST /checkout/ (cookie + CSRF + request_token)
  V->>V: ตรวจ session/CSRF/rate-limit
  V->>D: SELECT order WHERE user + request_token
  alt พบ Order เดิม (duplicate)
    D-->>V: existing order
    V-->>C: 302 redirect ไป Order เดิม
  else ไม่พบ
    V->>D: INSERT Order + OrderItem (atomic)
    D-->>V: order_id, status=pending
    V-->>C: 302 redirect หน้า Success + PromptPay QR
    V->>B: on_commit → ส่งอีเมลยืนยัน
    C->>V: POST อัปโหลดสลิป (CSRF)
    V->>O: ตรวจ SHA256/keyword/±1฿/วันที่
    O-->>V: ผ่าน → paid
    V->>D: UPDATE status=paid
    V->>L: แจ้งเตือนสถานะ
    L-->>V: 200 Delivered
    V-->>C: แสดงสถานะ + reason code
  end
```

---

## 5. งานที่ 4: การออกแบบฐานข้อมูลและระบบจัดเก็บข้อมูล

### 5.1 โครงสร้างตารางฐานข้อมูลและความสัมพันธ์ (ER-Diagram Summary)

**1. Users / Profiles** (Django `auth_user` + `accounts_profile`)

- `id` (PK), `username`, `email` (UNIQUE ตามกฎ Registration), `password`
- `profile_id` (PK, OneToOne → user), `notification_settings`

**2. Addresses**

- `address_id` (PK, UUID), `user_id` (FK), `recipient_name`, `phone_number`, `province`, `district`, `zip_code`, `is_default`

**3. Products**

- `product_id` (PK, UUID), `slug` (UNIQUE, INDEX), `name`, `size` (นิ้ว), `price`, `box_price`, `image_key`, `description`, `is_active`

**4. Carts / CartItems**

- `cart` ใช้ **session key** (ไม่ require login ตามGuest checkout pattern)
- `cart_item_id` (PK), `session_key`, `product_id` (FK), `quantity`, `with_box`

**5. Orders**

- `order_id` (PK, UUID), `user_id` (FK), `request_token` (UNIQUE ร่วมกับ user), `status` (pending/paid/shipping/completed/cancelled), `total_amount`, `shipping_fee`, `payment_method` (promptpay/cod/pickup), `tracking_number`, `carrier`, `created_at`

**6. OrderItems / OrderLogs**

- `order_item_id` (PK), `order_id` (FK), `product_id` (FK), `quantity`, `price_at_purchase`, `box_qty`
- `log_id` (PK), `order_id` (FK), `old_status`, `new_status`, `changed_at`, `changed_by`

**7. Reviews**

- `review_id` (PK), `user_id` (FK), `product_id` (FK), `rating` (1–5), `comment`, `UNIQUE(user_id, product_id)` — ลบได้เฉพาะ admin

**8. Coupons**

- `code` (PK), `discount_type` (percent/fixed), `discount_amount`, `usage_limit`, `used_count`, `is_active`

**9. PaymentVerifications / SlipEvidence**

- `verification_id` (PK), `order_id` (FK), `status`, `reason_code`, `verified_at`
- `evidence_id` (PK), `verification_id`/`order_id` (FK), `s3_object_key`, `slip_hash` (SHA256, UNIQUE), `bank_reference` (UNIQUE เมื่อมีค่า), `uploaded_at`

**สรุป Cardinalities**

- Users 1 — 1 Profile
- Users 1 — N Addresses
- Users 1 — N Orders
- Products 1 — N CartItems
- Orders 1 — N OrderItems
- Orders 1 — N OrderLogs
- Orders 1 — 0..1 PaymentVerification
- PaymentVerification 1 — N SlipEvidence
- Products 1 — N Reviews; Users 1 — N Reviews (1 รีวิวต่อ 1 สินค้า)

### 5.2 Cloud Storage Strategy สำหรับไฟล์ภาพสลิปและรูปสินค้า

**เหตุผลที่ไม่ควรเก็บรูปภาพเป็น BLOB ใน Relational Database**

- ป้องกัน **Database Bloat** — สลิปและรูปสินค้าเป็น binary ที่โตเร็วกว่าข้อความมาก
- ลดระยะเวลา **Backup / Restore** ของ `pizza_db` (ตาราง Order ยังเล็กและ restore ได้เร็ว)
- ป้องกันการใช้พื้นที่ **RAM Buffer Cache** ของ PostgreSQL ไปกับข้อมูลที่ไม่ได้ query บ่อย
- ประหยัดค่า Storage: **Amazon S3 ถูกกว่า Managed DB Storage ประมาณ 3–5 เท่า**
- สอดคล้อง **PDPA**: ออก presigned URL อายุ 15 นาที + ลบไฟล์สลิปของออเดอร์ที่จบแล้วหลัง 30 วัน (`cleanup_old_slips`) โดยไม่ลบ record การขาย

> **สถานะจริง:** ขณะพัฒนาใช้ local `media/products/` และ `media/slips/` (มี `cleanup_old_slips --dry-run` ให้ตรวจก่อนลบ) — แผน S3/presigned URL เป็น production design สำหรับงาน deploy ในคืบหน้า #2

---

## 6. งานที่ 5: ข้อกำหนดอินเทอร์เฟซระบบ (API Specification / Contract)

> หมายเหตุ: ระบบใช้ **session cookie + CSRF** แทน JWT (ปรับจากต้นฉบับ) และ Guest สามารถค้นหาสินค้าได้โดยไม่ต้อง login — Header `Authorization` จึงไม่บังคับสำหรับ Endpoint แรก

### 6.1 Endpoint 1: Search Product

`GET /api/v1/products/search` _(ในระบบจริงคือ `GET /products/?q=...`)_

**Headers:** `Accept: application/json` _(ไม่บังคับ Authorization — Guest ค้นหาได้)_

**Parameters:**

- `q` — คำค้นหาภาษาไทย/อังกฤษ (เช่น “10”, “แป้งพิซซ่า”)
- `size` — ขนาดเป็นนิ้ว (เช่น `10`)
- `sort` — `price_asc` | `price_desc` | `rating`

**Response 200 OK:**

```json
{
  "status": "success",
  "data": [
    {
      "slug": "10-inch",
      "name": "แป้งพิซซ่า 10 นิ้ว",
      "size": 10,
      "price": 27,
      "box_price": 5,
      "rating": 4.6,
      "thumbnail_url": "https://cdn.example.com/products/10.jpg"
    }
  ]
}
```

**Response 400 Bad Request:**

```json
{
  "status": "error",
  "code": "INVALID_QUERY_PARAMETER"
}
```

### 6.2 Endpoint 2: Create Order

`POST /api/v1/orders` _(ในระบบจริงคือ `POST /checkout/`)_

**Headers:** `Cookie: sessionid=...`, `X-CSRFToken: <TOKEN>`, `Content-Type: application/json`

**Request Body:**

```json
{
  "address_id": "UUID",
  "items": [
    { "product_id": "UUID", "quantity": 2, "with_box": true }
  ],
  "shipping_method": "carrier",
  "payment_method": "promptpay",
  "coupon_code": null,
  "request_token": "secrets.token_urlsafe() จาก session"
}
```

**Response 201 Created:**

```json
{
  "status": "success",
  "message": "บันทึกคำสั่งซื้อสำเร็จ",
  "data": {
    "order_id": "UUID",
    "status": "pending",
    "total_amount": 64,
    "shipping_fee": 75,
    "payment_qr_url": "https://cdn.example.com/qr/order-UUID.png"
  }
}
```

**Response 409 Conflict** _(แก้จากโค้ดเดิม `APPOINTMENT_SLOT_CONFIDENTIAL` ที่เขียนผิด)_:

```json
{
  "status": "error",
  "code": "DUPLICATE_ORDER_REQUEST",
  "message": "คำสั่งซื้อนี้ถูกสร้างแล้ว (request_token ซ้ำ) — กำลังนำไปหน้า Order เดิม"
}
```

**Response 400 Bad Request:**

```json
{
  "status": "error",
  "code": "INVALID_ADDRESS_OR_SHIPPING",
  "message": "กรุณาตรวจสอบที่อยู่จัดส่งและจำนวนถาด"
}
```

### 6.3 Endpoint 3: Upload Payment Slip _(เพิ่มเติมจากต้นฉบับ — เป็นฟีเจอร์หลักของโปรเจกต์)_

`POST /api/v1/orders/{order_id}/payment-evidence`

**Headers:** `Cookie: sessionid=...`, `X-CSRFToken: <TOKEN>`, `Content-Type: multipart/form-data`

**Request Body:** `slip` (ไฟล์รูป JPG/PNG), `bank_reference` (ไม่บังคับ)

**Response 200 OK:**

```json
{
  "status": "success",
  "message": "ตรวจสลิปผ่าน ออเดอร์ถูกอัปเดตเป็นชำระแล้ว",
  "data": { "order_status": "paid", "reason_code": "VERIFIED" }
}
```

**Response 409 Conflict:**

```json
{
  "status": "error",
  "code": "REUSED_OR_MISMATCHED_SLIP",
  "message": "สลิปซ้ำ / จำนวนเงินไม่ตรง / วันที่ไม่อยู่ในช่วงที่กำหนด — คงสถานะ pending ให้แอดมินตรวจสอบ"
}
```

---

## 7. สรุปการปรับข้อมูลจากต้นฉบับ SmartDent → Amazing Pizza

| ต้นฉบับ (SmartDent) | ปรับเป็น (Amazing Pizza) |
|---|---|
| คลินิกทันตกรรม / คนไข้ / ทันตแพทย์ / เตียง / นัดหมาย | ร้านแป้งพิซซ่า / ลูกค้า / แอดมิน / จำนวนถาด / คำสั่งซื้อ |
| PDPA: ประวัติการรักษา + ฟิล์มเอกซเรย์ | PDPA: เบอร์โทร ที่อยู่ และสลิปโอนเงิน |
| JWT + RBAC | Django Session + Google OAuth + RBAC (`staff_member_required`) |
| ฟิล์ม X-ray บน S3 + presigned URL | รูปสลิป/รูปสินค้าบน S3 + presigned URL (dev ใช้ `media/`) |
| React + TypeScript + Tailwind | Django Templates + Bootstrap 5.3 + JS (Fetch/SSE) |
| Node.js + Express | Django 5.2 + Python 3.11 |
| QueueValidation / Double Booking | Checkout idempotency (`request_token`) + `transaction.atomic()` กัน Order ซ้ำ |
| LINE แจ้งนัดหมาย | LINE + Email แจ้งทุกการเปลี่ยนสถานะออเดอร์ |
| ตาราง Patients/Dentists/Appointments/Treatments/XRayFiles | ตาราง Users/Addresses/Products/Carts/Orders/OrderItems/Reviews/PaymentVerifications/SlipEvidence |
| `GET /patients/search`, `POST /appointments` | `GET /products/search`, `POST /orders`, `POST /orders/{id}/payment-evidence` |
| โค้ด 409 `APPOINTMENT_SLOT_CONFIDENTIAL` (เขียนผิด) | โค้ด 409 `DUPLICATE_ORDER_REQUEST` (แก้ไขแล้ว) |
| ทีม 3–4 คน | งานเดี่ยว (Individual Project) — คงเหตุผลเลือก 3-Tier แต่ปรับบริบท |
