# PROBLEMS LOG — บันทึกปัญหาและการตัดสินใจทางเทคนิค

> **หมายเหตุการกู้คืน:** ไฟล์ต้นฉบับถูกลบโดยไม่ตั้งใจและไม่มีเนื้อหาเดิมเหลืออยู่ในระบบ ฉบับที่สร้างขึ้นใหม่นี้จัดทำจากข้อมูลที่ยังตรวจสอบได้ใน `context.md`, `README.md`, `AI_MECHANISM_SUMMARY.md` และ `PAYMENT_VERIFICATION_SUMMARY.md` เท่านั้น จึงเป็น **สรุปเหตุการณ์ที่ยืนยันได้** ไม่ใช่บันทึกดีบักต้นฉบับทั้งหมด หากพบ backup ใน Recycle Bin / OneDrive version history / editor tab ควรนำมาแทนที่ไฟล์นี้

---

## 1. AI: ย้ายผู้ให้บริการ Groq → Cerebras → Google Gemini

- ระบบเคยทดลอง Groq และ Cerebras ก่อนมาลงตัวที่ Gemini
- **เหตุผลที่เลือก Gemini:** โควตา free tier ใช้งานได้จริง (~250–1,500 req/วัน/key, รีเซ็ต 14:00 น. เวลาไทย) และโมเดลตอบภาษาไทยได้ดีกว่าในบริบทร้าน
- **การตัดสินใจที่ยังใช้อยู่:** เรียกผ่าน OpenAI-compatible endpoint `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` ด้วย `requests` ไม่ใช้ SDK แยก key ลูกค้า/แอดมินเพื่อแยกโควตา
- รายละเอียดเพิ่มเติม: `AI_MECHANISM_SUMMARY.md`, `context.md` หัวข้อ AI Model

## 2. AI: thinking model ตอบว่าง (empty response)

- **อาการ:** Gemini 3.x "คิดก่อนตอบ" กิน token ไปกับ reasoning จนบางครั้งได้คำตอบว่าง แม้จะตั้ง `max_tokens` ไว้ก็ตาม
- **วิธีแก้ที่ใช้จริง:** ส่ง `reasoning_effort: "minimal"` ทุก request
- **ข้อพิสูจน์ที่ record ไว้:** การลด `max_tokens` จาก 300→220 / 600→450 เพื่อความเร็วถูก **ย้อนกลับ** เพราะวัดแล้วคำตอบ 1 token ยังใช้เวลา ~80 วิเท่ากัน → คอขวดไม่ใช่จำนวน token ที่ขอ แต่เป็นเวลาก่อน token แรกออกมา (ฝั่ง Gemini)
- ผลที่ได้: ลดโอกาสตอบว่างโดยยังไม่เสียความสามารถตอบรายการยาวของแอดมิน

## 3. AI: watchdog กัน hang ถาวร

- non-streaming call ใช้ `ThreadPoolExecutor` เป็น hard deadline (~90–100s) ถ้าเกินจะได้ `RuntimeError` แล้ว caller ส่งข้อความให้ลูกค้าโทร 083-440-8596 แทนการค้างหน้าเว็บ
- streaming ใช้ connect 10s / read 60s ต่อ chunk (จำกัดเฉพาะช่วงเงียบระหว่าง token ไม่ใช่ทั้งคำตอบ)
- มีสองทาง fallback เมื่อเจอ 429/quota/404: customer ขยืม key แอดมินได้เฉพาะก่อนเริ่ม stream, admin สลับไป key หลัก + flash

## 4. AI: อาการ "ดูเหมือน buffer ทั้งก้อน" ตอน stream

- **อาการที่เข้าใจผิด:** ทดสอบด้วย client script แล้วเห็นข้อความมาทีเดียว คิดว่า Django `runserver` buffer
- **สาเหตุจริง:** `iter_lines()` ของ script รอ 512 ไบต์ก่อนคืนค่า ไม่ใช่ฝั่ง server
- **วิธีตรวจ:** อ่านเป็น byte-level พบว่า `StreamingHttpResponse` (SSE `meta` → `chunk` → `done`) ส่งออกมา real-time ทั้งบน dev server และ browser (`fetch().body.getReader()`)

## 5. OCR/สลิป: พัฒนา 4 รอบจนเป็น Final Flow v1

| รอบ | สิ่งที่เปลี่ยน | ปัญหาที่ปิดได้ |
|-----|----------------|----------------|
| เดิม | อ่านตัวหนังสือด้วย OCR อย่างเดียวแล้วอนุมัติเลย | — (ปลอมง่ายมาก) |
| 2 | QR-first อ่าน QR ในสลิปก่อน ค่อย fallback OCR | สลิปซ้ำ (SHA256), QR ของร้านถูกนำมาใช้ซ้ำ, ออเดอร์ที่ยกเลิกถูกดันกลับเป็น paid |
| 3 | เพิ่ม Bank+Ref, เช็คเวลาธุรกรรม, spending cap 3,000฿ | ครอป/บีบอัดรูปแล้วใช้ซ้ำ, สลิปเก่า, จำกัดความเสียหายสูงสุด |
| 4 (Final Flow v1) | แยกตาราง `PaymentVerification` / `SlipEvidence`, reason code, กัน race condition | อัปโหลดพร้อมกัน 2 คำขอทำให้ error แล้วไม่มีบันทึกเหลือเลย (ออเดอร์ค้างเงียบๆ) |

- **ความเสี่ยงที่ยังยอมรับ:** ผู้โจมตีที่เขียนโปรแกรมปลอม QR เองได้ครบทุกเงื่อนไขยังผ่านได้ — ปิดสนิทได้ก็ต่อเมื่อจ่ายเงินเชื่อมบริการตรวจสลิปกับธนาคารจริง
- รายละเอียดเต็ม: `PAYMENT_VERIFICATION_SUMMARY.md`

## 6. ระบบออเดอร์: ค่าส่งและราคาสินค้าเปลี่ยนกลางทาง

- ระบบเดิมคิดค่าส่ง **ตามจังหวัด 4 โซน** และฟรีเมื่อยอด ≥500฿
- กฎธุรกิจใหม่ของร้านคือคิด **ตามจำนวนถาดรวมทั้งออเดอร์** และฟรีเมื่อครบ 50 ถาด → แก้ `products/shipping.py` ให้มี `SHIPPING_TIERS`, `FREE_SHIPPING_MIN_TRAYS` และเก็บ alias `FREE_SHIPPING_THRESHOLD` ไว้สำหรับ caller/เทสต์เก่า
- `province` ยังรับเป็น parameter เพื่อความเข้ากันได้ แต่ไม่มีผลต่อราคาแล้ว
- ราคา/ขนาดสินค้าปรับตาม `context.md` (3" 3฿ ขั้นต่ำ 100 แผ่น → 12" 35฿, ค่ากล่องแยกตาม `Product.box_price` แทน `settings.BOX_PRICE`)

## 7. ความปลอดภัย: IDOR ใน AI chat

- เคยพบว่าการค้นออเดอร์ผ่าน AI chat สามารถอ่านออเดอร์ของคนอื่นได้หากรู้เลขที่
- **วิธีแก้:** scoping ทุก query ด้วย `request.user` ใน `products/ai_views.py` / `ai_customer.py` + มีเทสต์กัน regression
- หลักการที่ใช้ต่อไป: ข้อมูลของผู้ใช้ต้องถูกกรองด้วยเจ้าของเสมอ แม้เป็น endpoint ที่ดูเหมือนอ่านอย่างเดียว

## 8. Slip retention

- รูปสลิปของออเดอร์ `completed`/`cancelled` ที่เก่ากว่า 30 วันถูกลบด้วย `cleanup_old_slips` (ลบเฉพาะไฟล์ ไม่ลบ Order)
- **ยังไม่ได้ตั้ง Task Scheduler อัตโนมัติ** — ต้องรันเองหรือตั้งตามวิธีใน README ถ้าต้องการให้ลบตาม schedule

## 9. AI chat: สตรีมไม่จริงเพราะขาด `stream: true` + เปลี่ยนมาใช้ Flash-Lite

- **อาการ:** แชทดูเหมือนรอนานแล้วตอบทีเดียว; ตอนวัด latency พบ "0 chunk / ตอบว่าง" ทั้งที่ API ตอบ 200
- **ต้นตอ:** `requests.post(..., stream=True)` เป็นแค่ตัวเลือกของ `requests` (ไม่โหลด response ทั้งก้อน) แต่ payload ที่ส่งไป Gemini **ไม่มี `"stream": true`** → API ตอบ JSON ก้อนเดียว → `_iter_sse_text()` หา `data:` ไม่เจอเลย
- **วิธีแก้:** `_stream_post()` เติม `stream=True` ลง payload ก่อนส่ง + มี regression test ใน `AIClientStreamWatchdogTests`
- **ผลวัดจริงรอบแรก (20 Nov 2026, key จริง, "Say OK"):** `gemini-3.5-flash-lite` token แรก **7.61 วิ / รวม 8.66 วิ** เทียบ `gemini-3.6-flash` **52.69 / 54.80 วิ**
- **ปัญหาที่ตามมา + แก้เพิ่ม:** (a) `gemini-2.5-flash-lite` ใช้ไม่ได้ (404 — Google ปิดให้ user ใหม่); (b) `gemini-3.5-flash-lite` latency แกว่ง 3.12–7.27 วิตามโหลด → เทียบแล้ว **`gemini-3.1-flash-lite` เร็ว/เสถียรกว่า: token แรก 1.39–2.22 วิ / รวม 2.17–3.05 วิ** (ทั้ง customer/admin key) จึงเปลี่ยนเป็นค่าเริ่มต้นของทั้ง 2 ฝั่ง; (c) SSE decoder เดิมให้ `requests` เดา encoding → ภาษาไทยเพี้ยนเป็น `à¸ªà¸§` แก้เป็น decode UTF-8 จาก bytes ใน `_iter_sse_text()` + regression test
- **การตั้งค่า:** `GEMINI_CUSTOMER_MODEL` / `GEMINI_ADMIN_MODEL` ใน `.env` (ค่าเริ่มต้น `gemini-3.1-flash-lite`), `GEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite` กันกรณีโมเดลใช้ไม่ได้, `GEMINI_REASONING_EFFORT` ตั้งเป็นค่าว่างได้ถ้าโมเดลไม่รองรับพารามิเตอร์นี้; วัดเองด้วย `python manage.py benchmark_ai --run --key admin|customer`
- **หมายเหตุ:** canned/deterministic reply ยังเร็วกว่า Gemini อยู่ดีเพราะไม่เรียก API เลย

---

## เอกสารที่เกี่ยวข้อง

- `context.md` — สถาปัตยกรรม/กฎธุรกิจ/AI Model ฉบับปัจจุบัน
- `AI_MECHANISM_SUMMARY.md` — ทำไมเลือก direct DB lookup แทน vector/RAG
- `PAYMENT_VERIFICATION_SUMMARY.md` — ประวัติ Final Flow v1 แบบละเอียด
- `TEST_CASES_AND_UAT.md` — สรุปผลทดสอบและ checklist UAT ที่ยังต้องทำจริง

---

## 10. Docker + Google (allauth) login พัง — แก้ 3 บั๊ก (2026-12-03)

Stack Docker (`docker-compose.yml`: `db` postgres:18 + `web` gunicorn, `DJANGO_DEBUG=False`, `SECURE_SSL_REDIRECT=False` + `.env`):

- **Cookie `Secure` เกินไปบน http** — production block `if not DEBUG` hardcode `SESSION_COOKIE_SECURE=True`/`CSRF_COOKIE_SECURE=True` → เบราว์เซอร์ไม่เก็บ/ส่ง session + CSRF ผ่าน `http://localhost:8000` → **login ไม่ผ่าน + `Session data corrupted`**. แก้ `config/settings.py` อ่าน env `SESSION_COOKIE_SECURE`/`CSRF_COOKIE_SECURE` (default ยัง True) + ตั้ง `False` ใน `.env`. (production ต้อง **HTTPS**.)
- **`django.contrib.sites` Site = `example.com`** → allauth callback `redirect_uri=http://example.com/...` → **Google `redirect_uri_mismatch`**. แก้ `Site(pk=1).domain='localhost:8000'`. Google Console ต้องตรง `http://localhost:8000/accounts/google/login/callback/`.
- **`ModuleNotFoundError: No module named 'jwt'` → 500** — Google callback ตรวจ id_token ผ่าน allauth `jwtkit` แต่ `requirements.txt` ไม่มี PyJWT; local `.venv` อาจมีติดมา แต่ Docker build ตรง ๆ ไม่มี. เพิ่ม **`PyJWT[crypto]>=2.8`** + `docker compose up -d --build`.
- **Google user ใหม่** `AutoConnectSocialAccountAdapter.save_user` → `is_active=False` + ส่ง email verify → `/verify/<id>/`; ต้องมี **SMTP** ใช้ได้ไม่งั้นเข้าไม่ได้. (`GOOGLE_OAUTH_CLIENT_ID/SECRET`, `SOCIALACCOUNT_LOGIN_ON_GET`, `ACCOUNT_EMAIL_VERIFICATION=none` แต่ custom gate `is_active`.)
- **Rate limit** `login` 10/60 → 429 + `LocMemCache` ต่อ worker → `cache.clear()`. **`DJANGO_SECRET_KEY`** ห้ามให้ Compose interpolate `$` (`$$` / ตัด `$` ออก; `$s8k`→`s8k`), เปลี่ยน key = session หลุด.
- **ทำซ้ำได้:** `docker compose up -d --build`, `docs/DOCKER_START_STOP.md`, `docs/DOCKER.md`. ห้าม `docker compose down -v`. บั๊กเวลา **`restart` ไม่พอต้อง `--build`** (COPY ตอน build).

