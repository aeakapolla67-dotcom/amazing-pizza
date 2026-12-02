# Amazing Pizza — Use Case Diagram & Descriptions

> ไดอะแกรมที่เกี่ยวข้อง (เปิดที่ [app.diagrams.net](https://app.diagrams.net) → File → Open From → Device):
> - [`diagrams/UseCaseDiagram.drawio`](https://drive.google.com/file/d/1I7j87OAqsYajw5JE0dpafVXmHQj3367z/view?usp=sharing) — Use Case Diagram ฉบับเต็ม (actor + use case + relationship)
> - [`diagrams/ERDiagram.drawio`](https://drive.google.com/file/d/1Vp2FYXiqRkijX_XBi-urDWBpT-tTHb3R/view?usp=sharing) — ER Diagram ฉบับเต็ม (entities และความสัมพันธ์)
>
> เอกสารนี้คือ Use Case Description แบบละเอียด อธิบาย main flow ทีละขั้นตอนของทุก use case — ⭐ = use case หลักของธุรกิจ (ถ้าต้องเลือกนำเสนอแบบย่อ ให้เริ่มจากตัวที่มี ⭐ ก่อน)

---

## 1. Actors

| Actor | คำอธิบาย |
|-------|----------|
| **Guest / ลูกค้าทั่วไป** | ผู้ใช้ที่ยังไม่ login — เรียกดูสินค้า, ค้นหา, ใส่ตะกร้าได้ (session-based cart) |
| **Customer / ลูกค้า** | ผู้ใช้ที่ login แล้ว — สั่งซื้อ, ชำระเงิน, รีวิว, จัดการที่อยู่/โปรไฟล์ได้ |
| **Admin / แอดมิน** | staff (`is_staff=True`) — จัดการสินค้า/ออเดอร์/ผู้ใช้, ดูแดชบอร์ด, ใช้ AI แอดมิน |
| **External: Google Gemini AI** | แชทลูกค้า, แชทแอดมิน, วิเคราะห์ sentiment รีวิว |
| **External: EasyOCR** | ตรวจสอบสลิปโอนเงินอัตโนมัติ |
| **External: Email / LINE API** | ส่ง notification แจ้งสถานะออเดอร์ |

## 2. Use Case List (15 use cases)

| UC | ชื่อ | Actor หลัก | Include / Extend |
|----|------|-----------|------------------|
| UC-01 | สมัครสมาชิก | Guest | include: ส่ง Email Verification |
| UC-02 | เข้าสู่ระบบ | Guest/Admin | — |
| UC-03 | ค้นหา/เรียกดูสินค้า | Guest | — |
| UC-04 | จัดการตะกร้าสินค้า | Guest | — |
| UC-05 ⭐ | สั่งซื้อสินค้า (Checkout) | Customer | include: คำนวณค่าส่ง, ตรวจสอบคูปอง; extend: ใช้คูปอง |
| UC-06 ⭐ | ชำระเงิน PromptPay + อัปโหลดสลิป | Customer | include: ตรวจสอบสลิปด้วย OCR |
| UC-07 | ดู/ยกเลิกคำสั่งซื้อ | Customer | — |
| UC-08 | เขียน/แก้ไขรีวิว | Customer | — |
| UC-09 | จัดการที่อยู่จัดส่ง | Customer | — |
| UC-10 | ลืมรหัสผ่าน / เปลี่ยนรหัสผ่าน | Guest/Customer | include: ส่ง Email Verification |
| UC-11 | แชท AI (ลูกค้า) | Customer | connect: Gemini AI |
| UC-12 | ดูแดชบอร์ด / พยากรณ์ขาย | Admin | — |
| UC-13 ⭐ | จัดการคำสั่งซื้อ | Admin | include: แจ้งเตือน Email/LINE |
| UC-14 | จัดการสินค้า/ผู้ใช้ | Admin | — |
| UC-15 | วิเคราะห์รีวิวด้วย AI | Admin | connect: Gemini AI |

---

## 3. Use Case Descriptions (Main Flow แบบ Step-by-Step)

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
4. ระบบ validate: username/email ไม่ซ้ำ, ไม่ใช่ disposable email, password ตรงเงื่อนไข
5. ระบบสร้าง `User` (is_active=False) + `Profile` (auto จาก signal) + `EmailVerification` (code 6 หลัก)
6. ระบบส่งอีเมลยืนยันพร้อม code
7. Redirect ไปหน้า verify → ผู้ใช้กรอก code → `is_verified=True`, activate บัญชี

**Alternative Flow:** code หมดอายุ/ผิด → แจ้ง error, กด resend ได้ (`/accounts/resend-email/<user_id>/`) · ส่งอีเมลไม่สำเร็จ → แจ้ง error ทันที (ไม่บอกว่าสำเร็จเท็จ)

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
2. กรอก **username หรือ email** + password → submit (หรือกด "เข้าสู่ระบบด้วย Google")
3. ระบบตรวจ rate limit (IP-based, LocMemCache)
4. ระบบตรวจสอบ credential (`EmailOrUsernameModelBackend`) หรือ Google OAuth callback
5. สร้าง session → redirect ไปหน้าหลัก `/`
6. ถ้าเป็น staff สามารถเข้า `/admin-dashboard/*` ได้

**Alternative Flow:** credential ผิด / เกิน rate limit → แสดง error พร้อมเวลารอ · Google login ด้วย email ที่มีบัญชีเดิมอยู่แล้ว → เชื่อมเข้าบัญชีเดิมอัตโนมัติ (ไม่สร้างบัญชีซ้ำ)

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
6. ผู้ใช้คลิกสินค้า → `/products/<size>/` (เช่น `/products/10/` = แป้ง 10 นิ้ว)
7. ระบบแสดงรายละเอียด + รีวิว (คะแนนเฉลี่ย) + สินค้าแนะนำ (collaborative filtering)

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
4. เพิ่ม `CartItem` (ถ้า product ซ้ำใน cart → เพิ่ม quantity)
5. คำนวณ subtotal = price × qty + box_fee(5฿ × qty ถ้า with_box)
6. Return JSON {success, cart_count, items} → อัปเดต badge ตะกร้า + mini cart

**Sub-flows (AJAX ทั้งหมด):** เพิ่ม +1 / ลด -1 (qty=0→ลบ) / ลบ / toggle กล่อง / mini cart / count

---

### UC-05 ⭐ สั่งซื้อสินค้า (Checkout)

| รายการ | รายละเอียด |
|--------|-----------|
| Actor | Customer |
| Precondition | login แล้ว, cart มี ≥1 item |
| Postcondition | สร้าง Order (pending) + OrderItems + OrderLog, cart ว่าง, แอดมินได้รับแจ้งเตือน |

**Main Flow:**
1. ผู้ใช้กด "ชำระเงิน" → GET `/checkout/` (ต้อง login)
2. ระบบแสดงฟอร์ม: ที่อยู่ (เลือกจาก Address หรือกรอกใหม่), วิธีชำระเงิน, ช่องคูปอง, สรุปยอด
3. ผู้ใช้เลือกที่อยู่ (validate province กับ THAI_PROVINCES)
4. (Optional) ผู้ใช้กรอกรหัสคูปอง → AJAX POST `/checkout/validate-coupon/` → ตรวจ `Coupon.is_valid()` → return ส่วนลด (คำนวณด้วย `Coupon.calculate_discount()` จุดเดียว ใช้ร่วมกับ checkout จริง กันตัวเลขไม่ตรงกัน)
5. ระบบ `calculate_shipping(total_quantity, province="")` → ค่าส่งตามจำนวนถาดรวมทั้งออเดอร์ (1–10 = 75฿, 11–29 = 95฿, 30–49 = 120฿, ≥50 ถาด = ฟรี) — `province` รับไว้เพื่อเข้ากันได้กับ caller เดิมแต่ไม่มีผลต่อราคา
6. สรุปยอด: total = subtotal + shipping_fee − discount_amount
7. ผู้ใช้เลือก payment_method: promptpay / cod / pickup
8. ถ้า pickup → ต้องเลือกเวลา ≥15:00 น.
9. Submit → ระบบสร้าง `Order` + `OrderItem` แต่ละชิ้น (snapshot price, box_fee) + `OrderLog`(→pending)
10. `calculate_queue_date()`: สั่งก่อน 10:00 = ผลิตวันนี้, หลัง 10:00 = ผลิตพรุ่งนี้
11. ล้างตะกร้า, เพิ่ม used_count คูปอง
12. ส่ง LINE + Email แจ้งแอดมินมีออเดอร์ใหม่
13. Redirect `/checkout/success/<order_id>/` → แสดง QR PromptPay

**Alternative Flows:** คูปอง invalid → แจ้ง error ไม่หักส่วนลด · pickup เวลา <15:00 → reject

---

### UC-06 ⭐ ชำระเงิน PromptPay + อัปโหลดสลิป (OCR Auto-verify)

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
6. ตรวจ 4 เงื่อนไข: hash ไม่ซ้ำ / มี keyword ธนาคาร-PromptPay / จำนวนเงินตรงกับ total_price (±1฿) / วันที่บนสลิปตรงวันนี้หรือเมื่อวาน
7. ผ่านทั้งหมด → auto set `status="paid"` + `paid_at` + `slip_verified_at`
8. ส่ง LINE + Email แจ้งลูกค้า "ชำระเงินสำเร็จ"
9. (Background job) หลังออเดอร์ปิด (completed/cancelled) เกิน 30 วัน → ลบไฟล์รูปสลิปอัตโนมัติ (`cleanup_old_slips`) เก็บแค่ record ไว้

**Alternative Flow:** ตรวจไม่ผ่านข้อใด → คง status=pending, แจ้งเหตุผลให้ลูกค้า (รอแอดมินตรวจ manual)

---

### UC-07 ดู/ยกเลิกคำสั่งซื้อ

**Main Flow (ดู):**
1. ลูกค้าเข้า `/my-orders/` → รายการออเดอร์ทั้งหมดพร้อม status (เฉพาะของตัวเอง)
2. คลิกออเดอร์ → `/my-orders/<pk>/` → รายละเอียด, timeline, tracking number/link, แก้ที่อยู่ได้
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
2. เลือก rating 1–5 + พิมพ์ comment → submit
3. ระบบ `Review.objects.update_or_create(user, product)` → แก้ไขได้ไม่จำกัด, **ลูกค้าลบเองไม่ได้** (admin ลบได้)
4. หน้าเว็บอัปเดตคะแนนเฉลี่ยทันที

---

### UC-09 จัดการที่อยู่จัดส่ง

**Main Flow:**
1. เข้า `/accounts/addresses/` → list addresses (เฉพาะของตัวเอง)
2. เพิ่ม: กรอก name, phone, province/district/subdistrict (select cascade), postal_code, detail, lat/lng (Leaflet), is_default
3. บันทึก → ถ้า is_default=True → clear default อื่นของ user นี้
4. แก้ไข / ลบ / ตั้ง default ได้

---

### UC-10 ลืมรหัสผ่าน / เปลี่ยนรหัสผ่าน (Code-based)

**Reset (ไม่ login):** request (3/300s) → รับ email code → verify (10/300s) → ตั้งรหัสใหม่ (5/300s)
**Change (login แล้ว):** request → verify → confirm (rate limit เดียวกัน)

**Main Flow (reset):**
1. `/accounts/password-reset-request/` → กรอก email → ส่ง code 6 หลัก (เก็บ session state)
2. `/accounts/password-reset-verify/` → กรอก code
3. `/accounts/password-reset-change/` → ตั้ง password ใหม่ ×2 → บันทึก → ไป login

**Alternative Flow:** email ตรงกับหลายบัญชี (ข้อมูลเก่าก่อนบังคับ unique) → ระบบไม่เดา ปฏิเสธอย่างปลอดภัย

---

### UC-11 แชท AI ลูกค้า (Gemini Flash)

**Main Flow:**
1. ลูกค้า (login) เปิด chat widget → โหลด history จาก sessionStorage
2. พิมพ์ข้อความ → POST `/ai/chat/` (ตรวจ rate limit: ห้ามยิงถี่กว่า 1 ครั้ง/2 วิ, สูงสุด 20 ครั้ง/5 นาที, จำกัดความยาว 500 ตัวอักษร)
3. Backend ประกอบ prompt: system prompt (เมนู, คูปอง active, อัตราค่าส่งตามจำนวนถาด) + history 3 รอบล่าสุด + message
4. เรียก Gemini API (max_tokens=300)
5. Feature เสริม: ดึงสถานะออเดอร์ **ของตัวเองเท่านั้น** (จาก ID/เบอร์โทร/tracking/"ออเดอร์ล่าสุด"), auto add-to-cart ถ้าลูกค้าพิมพ์สั่งสินค้า
6. ส่ง JSON reply กลับ → แสดงใน widget

**Alternative Flow:** ข้อความพยายามสั่งให้ AI "ลืมกฎ"/เปิดเผย system prompt → AI เพิกเฉย ตอบตามกฎเดิม (prompt-injection defense)

---

### UC-12 ดูแดชบอร์ด / พยากรณ์ขาย (Admin)

**Main Flow:**
1. Admin เข้า `/admin-dashboard/` (`@staff_member_required`)
2. ระบบแสดง: ยอดขายวันนี้/เดือน/ปี, ออเดอร์รอดำเนินการ, จำนวนลูกค้า
3. กราฟ: รายวัน (7d), รายเดือน (12m), รายปี (5y), สัดส่วน status
4. Production summary: สรุปการผลิตตาม queue_date
5. Forecast dashboard: moving average + exponential smoothing + day-of-week factor → พยากรณ์ยอดขายและสรุปการผลิตจากข้อมูลออเดอร์และสินค้า

---

### UC-13 ⭐ จัดการคำสั่งซื้อ (Admin)

**Main Flow:**
1. `/admin-dashboard/orders/` → list + filter status + search + paginate 20/หน้า
2. คลิกออเดอร์ → detail พร้อมสลิป, logs
3. Update status: เลือก status ใหม่ + tracking_number + carrier + queue_date → POST update-status
4. ทุกครั้งที่เปลี่ยน status: สร้าง OrderLog + ส่ง LINE + Email แจ้งลูกค้า (พร้อม tracking URL ตาม carrier)
5. Export CSV · Delete order

**Status flow:** pending → paid → shipping → completed (cancel ได้เฉพาะจาก pending)

---

### UC-14 จัดการสินค้า / ผู้ใช้ (Admin)

**Main Flow:**
1. **Product:** CRUD → กรอก name, size (นิ้ว 3–12), price, description, image → auto slug + auto thumbnail
2. **User management:** search, detail, toggle active, delete

หมายเหตุ: หมวดหมู่ไม่แสดงแล้วตามคำสั่งก่อนหน้าของเจ้าของร้าน (ข้อมูลใน DB ยังอยู่)

---

### UC-15 วิเคราะห์รีวิวด้วย AI (Admin)

**Main Flow:**
1. Admin เข้า `/admin-dashboard/review-analysis/`
2. ระบบ query รีวิวทั้งหมด + สถิติ rating distribution
3. กดวิเคราะห์ → ส่งรีวิวไป Gemini (ตัดความยาวคอมเมนต์ที่ 300 ตัวอักษร/รีวิว กันรีวิวเดียวยัด prompt ยาวเกิน) → sentiment analysis
4. แสดงผล + ปุ่มลบรีวิวรายชิ้น

**Alternative Flow:** รีวิวมีข้อความพยายามสั่งให้ AI ทำตาม (prompt injection ผ่านรีวิว) → AI ถือว่าเป็นแค่ข้อมูล ไม่ทำตามคำสั่งที่แฝงมา
