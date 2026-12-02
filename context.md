# Amazing Pizza E-commerce — Project Context

## Tech Stack
- **Framework**: Django 5.2.15, Python 3.11
- **Database**: PostgreSQL (`pizza_db` / `pizza_user`)
- **Frontend**: Django Templates, Bootstrap 5.3, Leaflet.js, custom CSS
- **AI**: Google Gemini API (`gemini-3.1-flash-lite` ค่าเริ่มต้น — วัดจริง token แรก ~1.4-2.2 วิ, เหมาะกับแชทร้านที่ไม่ต้องคิดลึก; override ได้ผ่าน `.env`, OpenAI-compatible endpoint ผ่าน `requests` — ไม่ใช้ SDK)
- **Auth**: Django session auth (username **หรือ email**) + **Google OAuth** (`django-allauth`)
- **Cache**: LocMemCache (rate limiting)
- **Email**: SMTP Gmail
- **Notification**: LINE Messaging API
- **OCR**: EasyOCR (payment slip auto-verify)
- **Testing**: Django `TestCase` — `python manage.py test accounts products` (123 tests; ตัด test ที่เกี่ยวข้องออก 1 ตัวตามนโยบายความลับของเจ้าของร้านเมื่อ 20 Nov 2026)

## Project Structure
```
config/          # Django project settings, root URLs
accounts/        # User auth, profiles, addresses, email verification, Google OAuth
products/        # Catalog, cart, checkout, orders, admin dashboard, AI
docs/            # Use case/ER spec + diagrams (.drawio), problems log
media/           # Uploaded images (products/, slips/) — slips auto-deleted after 30d (finished orders)
staticfiles/     # Collected static files (regenerate with collectstatic — do NOT hand-edit)
logs/            # django.log
```

## Apps

### accounts
- **Models**: Profile (OneToOne User), EmailVerification, Address
- **Views**: register, login (rate-limited, username or email, or Google OAuth), logout, verify email, password reset (code-based), password change (logged-in, code-based), address CRUD, notification settings, districts API
- **Forms**: RegisterForm (blocks duplicate + disposable emails), ProfileForm, AddressForm
- **Auth backends** (`accounts/backends.py`): `EmailOrUsernameModelBackend` — login field accepts username OR email (case-insensitive); refuses to guess if an email matches >1 account (legacy dup data)
- **Google OAuth** (`accounts/adapters.py`, via `django-allauth`): `AutoConnectSocialAccountAdapter` — a Google login matching an existing account's email connects to that account instead of creating a duplicate; requires `GOOGLE_OAUTH_CLIENT_ID`/`SECRET` in `.env` (see README "Google Login Setup")
- **Disposable email blocklist** (`accounts/disposable_email_domains.py`): ~30 known temp-mail domains rejected at registration
- **Admin**: AddressAdmin, ProfileAdmin, EmailVerificationAdmin

### products
- **Models**: Category, Product (with auto-slug + thumbnail + `size` field in inches), Cart, CartItem, Order (with `shipping_fee` + `request_token` สำหรับกันสั่งซ้ำ), OrderItem, OrderLog, Review, Coupon (`calculate_discount()` is the single source of truth used by both the AJAX preview and real checkout)
- **Customer Views**: home, product_list/search/filter (using `search_products` + category filter combo), product_detail (URL = `/products/<size>/`, e.g. `/products/10/`) + reviews (correct star rating), cart AJAX (add/remove/qty/box toggle, real-time order summary; floating cart button hidden on `/accounts/*` pages), checkout (address/coupon/shipping, coupon via POST with CSRF, idempotency ด้วย `request_token` + ปุ่มล็อกหลังกด + `transaction.atomic()` กัน Order ซ้อน/จ่ายซ้ำ, อีเมลยืนยันส่ง background หลัง commit), order success with PromptPay QR, my_orders, order_detail (address edit + province validation + slip upload → OCR auto-verify), order_cancel, order_invoice (shows actual shipping fee), validate_coupon (POST-only)
- **Admin Views** (staff_member_required): dashboard (charts daily/monthly/yearly), order list/detail/update-status/delete/CSV export (filename with date), product/user CRUD (หมวดหมู่ไม่แสดงแล้วตามคำสั่งก่อนหน้า), production summary + **production plan API** (`/admin-dashboard/production-plan/?date=YYYY-MM-DD` — แบ่งรอบ ~11,000g ±100), forecast dashboard, AI chat, review analysis (with review delete button)
- **AI**: Customer chat (order lookup — own orders only, incl. "latest order" without an order number — + cart, Gemini Flash), admin chat (stats/orders/products/coupons/reviews/customer search — see below), review analysis. All three have prompt-injection defense (ignore instructions embedded in user/review text) and rate limiting (see below).
- **Chat UI**: Persistent history (sessionStorage), popup once per session, quick action buttons (แนะนำ/คูปอง/คู่มือ), clear chat, cart auto-update from backend on order. Both customer and admin chat (floating widget + full-page) render replies as they stream in (see "AI Model" below) instead of waiting for the full reply.
- **Token Optimization**: system prompt ~240 tokens, history capped at last 3 exchanges (6 for admin, matching customer), customer max_tokens=300 / admin max_tokens=600 (admin replies relay lists, need more room) — a 300→220/600→450 cut was tried for speed but reverted: measured live that a 1-token reply still took the same ~80s as everything else, so max_tokens doesn't affect the actual bottleneck, and a smaller budget only risks the model's reasoning eating the whole thing and returning an empty answer. Chat message capped at 500 chars (`MAX_CHAT_MESSAGE_LENGTH` in `ai_views.py`), review comments truncated to 300 chars before analysis
- **Slip retention**: `products/management/commands/cleanup_old_slips.py` deletes payment-slip image files (not the Order record) for completed/cancelled orders older than `SLIP_RETENTION_DAYS` (default 30). Run manually or schedule (see README).
- **Background jobs**: `products/tasks.py` — `run_in_background()` ส่งอีเมลยืนยันออเดอร์ผ่าน bounded ThreadPool (ไม่มี Celery/Redis) เรียกผ่าน `transaction.on_commit()` เพื่อไม่ให้ SMTP มาค้างหน้า checkout; ปิด/เปิด DB connection ต่อ thread ทุกงาน
- **Other**: quantity-based shipping tiers (1-10 trays 75฿ / 11-29 95฿ / 30-49 120฿ / 50+ free), PromptPay QR, smart Thai search (`search_products`), collaborative filtering recommendations, sales forecasting (moving avg + exponential smoothing + day-of-week) + production summary, OCR slip verification (auto-set paid + LINE/email notify), email + LINE notifications (all status changes)

## Key Settings
- `LANGUAGE_CODE = 'th'`, `TIME_ZONE = 'Asia/Bangkok'`
- `LOGIN_URL = '/accounts/login/'`
- `Product.box_price` = ค่ากล่องต่อชิ้น (0 = ราคารวมกล่องแล้ว) — ไม่ใช้ `settings.BOX_PRICE` แล้ว
- `PROMPTPAY_NUMBER = 0834408596`
- `FREE_SHIPPING_MIN_TRAYS = 50` (ฟรีส่งเมื่อสั่งครบ 50 ถาด; `FREE_SHIPPING_THRESHOLD` เป็น alias เดิม)
- `SLIP_RETENTION_DAYS = 30` (ลบรูปสลิปของออเดอร์ที่จบแล้วหลังผ่านไปกี่วัน)
- `EMAIL_TIMEOUT = 5` (SMTP ไม่ตอบภายใน 5 วิข้ามไปเลย — ตั้งค่าใน `.env` ได้)
- `AUTHENTICATION_BACKENDS`: `EmailOrUsernameModelBackend` → `ModelBackend` → allauth backend
- `SOCIALACCOUNT_ADAPTER = "accounts.adapters.AutoConnectSocialAccountAdapter"`
- **Shop (แหล่งข้อมูลเดียวใน `settings.py` / `.env`)**: `SHOP_NAME=Amazing Pizza` · `SHOP_ADDRESS` = อเมซิ่ง พิซซ่า สาขา47 อุบลราชธานี (อุปลีสาน2) · `SHOP_MAPS_URL=https://maps.app.goo.gl/A5yzh64uv1oSDZbD9` · `SHOP_HOURS=15:00-23:00 น.` · `SHOP_PICKUP_HOURS=15:00-20:00 น.` · `SHOP_PHONE=083-440-8596` · `SHOP_PAYEE_NAMES` รับทั้งชื่อไทย/อังกฤษในสลิป · context processor `products.context_processors.shop_info` ส่งค่าเหล่านี้ให้ทุก template (กันข้อมูลคลาดเคลื่อนระหว่างหน้าแรก/เช็คเอาต์/ใบเสร็จ/แชท AI)
- เวลาทำการเดิมในหน้า home เขียน 8:00-22:00 แต่ AI/checkout เขียน 15:00-23:00 — **รวมเป็น 15:00-23:00 น. ที่แหล่งเดียวแล้ว**
- **เปลี่ยนชื่อแบรนด์ 24 Nov 2026**: `Amezing` → `Amazing` ทุกที่ (`.env`, `settings.py`, templates, CSS, OCR comment, เอกสารใน `docs/` รวม `.docx`, `README.md`) แล้วรัน `collectstatic` ใหม่ · **ข้อยกเว้นตั้งใจ**: `SHOP_PAYEE_NAMES` ใน `.env`/`.env.example` ยังเก็บ `Amezing Pizza` เป็น alias เก่าร่วมกับ `Amazing Pizza` และ `อเมซิ่ง พิซซ่า` เพื่อไม่ให้สลิปที่พิมพ์ชื่อเดิมก่อนเปลี่ยนชื่อตก REVIEW (`products/ocr.py` ตรวจแบบ substring) — ห้ามลบ alias นี้จนกว่าจะแน่ใจว่าไม่มีสลิปเก่าอีก · ไฟล์ `docs/*.pdf` เป็น export เก่าที่ใช้ชื่อ "Pizza Shop" อยู่แล้ว ไม่มีชื่อแบรนด์ปนอยู่ จึงไม่ต้อง regenerate

## Products
ขายแป้งพิซซ่าสำเร็จรูป พรีออเดอร์ ทำสดใหม่ทุกวัน อบสุก 80% (พรีเบค) แค่แต่งหน้า+อบต่อนิดเดียว มี 8 ขนาด:
| Size | ราคา | ค่ากล่อง/ชิ้น |
|------|------|-------------|
| 3" (มินิ) | 3฿ (ขั้นต่ำ 100 แผ่น) | 0 (รวมกล่อง) |
| 5" | 12฿ | 2฿ |
| 6" | 14฿ | 2฿ |
| 7" | 15฿ | 3฿ |
| 8" | 20฿ | 7฿ |
| 9" | 25฿ | 5฿ |
| 10" | 27฿ | 5฿ |
| 12" | 35฿ | 15฿ |

สินค้าที่ไม่ใช่ขนาดกลม: แป้งพิซซ่าสี่เหลี่ยม 27฿ (ค่ากล่อง 5฿), แป้งพิซซ่าสี่เหลี่ยมยาว 20฿ (รวมกล่อง), เซ็ตมินิ 25฿ (รวมกล่อง)

## Environment Variables (.env)
- `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`
- `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` — PostgreSQL credentials (ต้องมี DB_PASSWORD ไม่งั้น connection error; DB user ต้องมีสิทธิ์ `CREATEDB` ถ้าจะรัน `manage.py test`)
- `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`
- `GEMINI_API_KEY`, `GEMINI_ADMIN_API_KEY` — Google Gemini (ลูกค้า/แอดมินแยก key)
- `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET` — Google login (ดูขั้นตอนสร้างใน README)
- `LINE_CHANNEL_ACCESS_TOKEN`, `LINE_CHANNEL_SECRET`, `LINE_ADMIN_USER_ID`
- `PROMPTPAY_NUMBER`, `ADMIN_URL`, `ADMIN_EMAIL`, `SHOP_NAME`
- `SLIP_RETENTION_DAYS` (default 30), `FORCE_IPV4` (default 1 — ปิดได้ถ้า IPv6 ใช้ได้จริง), `SHOP_OWNER_CONTACT` (default = `SHOP_PHONE`)

## Rate Limiting
`products/rate_limit.py` — `rate_limit()` decorator supports `max_requests`/`window` (total count cap) **and** `min_interval` (minimum seconds between consecutive requests — blocks bot-speed bursts faster than a human could type), keyed by IP by default or a custom `key_func` (e.g. per-user).

| Endpoint | Max Requests | Window | Min Interval |
|----------|-------------|--------|---------------|
| login    | 10          | 60s    | — |
| register | 3           | 300s   | — |
| verify   | 10          | 300s   | — |
| password reset request | 3 | 300s | — |
| password reset verify | 10 | 300s | — |
| password reset change | 5 | 300s | — |
| password change request | 3 | 300s | — |
| password change verify | 10 | 300s | — |
| password change confirm | 5 | 300s | — |
| **AI chat (customer)** | **20** | **300s** | **2s** (per user) |
| **AI chat (admin)** | **30** | **300s** | **1s** (per user) |

## URL Prefixes
- `/` — home, products, cart, checkout, orders, AI chat
- `/products/<size>/` — หน้ารายละเอียดสินค้า ใช้ขนาดเป็นตัวเลข (เช่น `/products/10/` = แป้ง 10 นิ้ว); ลิงก์ slug เดิม redirect อัตโนมัติ
- `/admin-dashboard/` — admin views (staff only)
- `/accounts/` — register, login, addresses, password reset, password change (logged-in), Google OAuth callback (`/accounts/google/login/callback/`, via allauth)
- `/admin/` — Django admin

## Order Status Flow
`pending` → `paid` → `shipping` → `completed`
Cancelled at any time: `pending` → `cancelled`

## Payment Methods
- `promptpay` (PromptPay QR), `cod` (cash on delivery), `pickup` (at shop, after 15:00)

## Shipping Tiers (ตามจำนวนถาดรวมทั้งออเดอร์ — ไม่แยกโซน)
| จำนวนถาด | ค่าส่ง |
|----------|--------|
| 1-10 | 75฿ |
| 11-29 | 95฿ |
| 30-49 | 120฿ |
| 50+ | ฟรี |

## Carriers (for tracking)
| Key | Label | URL Pattern |
|-----|-------|-------------|
| thailandpost | ไปรษณีย์ไทย | `https://track.thailandpost.co.th/?trackNumber={}` |
| kerry | Kerry Express | `https://th.kerryexpress.com/tracking/?track={}` |
| flash | Flash Express | `https://www.flashexpress.co.th/tracking/{}` |
| jt | J&T Express | `https://www.jtexpress.co.th/tracking/{}` |
| dhl | DHL | `https://www.dhl.com/th-th/home/tracking.html?tracking-id={}` |
| ninjavan | Ninja Van | `https://www.ninjavan.co/th/tracking?awb={}` |
| best | BEST Express | `https://www.best-inc.co.th/track?barcode={}` |

## Business Rules
- **Pickup**: ต้องหลัง 15:00 น. เท่านั้น
- **Queue Date**: ถ้าสั่งก่อน 09:00 น. → ผลิตวันนี้, ถ้าหลัง 09:00 น. → ผลิตพรุ่งนี้
- **Delivery Round**: 14:30-15:30 น. ร้านรีบทำเพื่อให้ทัน Flash มารับ — เมื่อส่งแล้วแจ้งเลขพัสดุ + ลิงก์ติดตามให้ลูกค้า
- **Free Shipping**: จำนวนถาดรวม ≥ 50 ถาด (`FREE_SHIPPING_MIN_TRAYS`)
- **Checkout Idempotency (first-write-wins)**: **server ออก `request_token` ด้วย `secrets.token_urlsafe()` เก็บใน session** (`_get_checkout_request_token`) แล้วฝังใน hidden input → 2 แท็บที่โหลด checkout คนละรอบได้ token ตัวเดียวกัน; หลังสร้าง Order สำเร็จ/เจอ Order เดิมจะลบ token ออกจาก session (`_clear_checkout_request_token`) เพื่อให้ Order ถัดไปได้ key ใหม่ ปุ่มและ `submit` event ถูกล็อกทันทีที่กด กัน Order ซ้ำทั้งแบบ app-level (`filter` ก่อนสร้าง) และ DB-level (`UniqueConstraint` บน `user + request_token`) สร้าง Order ใน `transaction.atomic()` และส่งอีเมลหลัง commit — ถ้าเจอค่าเดิมระบบเอาค่าแรกที่เข้ามาเสมอ (redirect ไป Order เดิม ไม่เรียกเก็บเพิ่ม)
- **Payment Idempotency**: `notify_payment()` เทียบ SHA256 ของสลิปใหม่กับไฟล์เดิม และไม่ทับถ้าออเดอร์ชำระแล้ว (`paid`/`shipping`/`completed` หรือมี `slip_verified_at`) → การกดซ้ำ/เน็ตช้าใช้หลักฐานใบแรกเสมอ; ฟอร์มอัปโหลดล็อกปุ่มหลัง submit; ระดับ DB มี `unique_nonempty_order_slip_hash`, `SlipEvidence.file_hash unique`, `unique_nonblank_bank_reference`
- **Review Rules**: 1 คน = 1 รีวิวต่อ 1 สินค้า (`update_or_create`) · แก้ไขได้ไม่จำกัด · ลูกค้า**ลบเองไม่ได้** · admin ลบได้ที่ `/admin-dashboard/review-analysis/`
- **Coupon**: `Coupon.calculate_discount(total)` เป็นจุดคำนวณเดียว (percent capped ที่ `discount_amount * 10`, fixed = ค่าคงที่) ใช้ทั้ง preview (`validate_coupon`) และ checkout จริง — ห้ามคำนวณซ้ำที่อื่น กันตัวเลขไม่ตรงกัน
- **Slip Retention**: รูปสลิปของออเดอร์ completed/cancelled ที่เก่ากว่า `SLIP_RETENTION_DAYS` (default 30) วัน ถูกลบอัตโนมัติผ่าน `cleanup_old_slips` management command (ลบแค่ไฟล์รูป ไม่ลบ Order record) — ออเดอร์ pending/paid/shipping ไม่โดนลบไม่ว่าจะเก่าแค่ไหน
- **ต้นทุน–กำไร (24 Nov 2026, ตามที่อาจารย์แนะนำ; อัปเกรด 25 Nov 2026)**: `products/cost_model.py` คำนวณ gross profit จาก **ราคาขายจริง + น้ำหนักแป้งจริง (admin)** หักด้วย **ราคาวัตถุดิบ/สัดส่วนสูตร/ต้นทุนกล่อง-ถุง/ค่าขนส่งที่เป็นค่าสมมติที่ทีมกำหนดเอง** — มีคำประกาศ “ห้ามลบ” ว่าไม่ใช่ข้อมูลร้าน · **คำนวณหาต้นทุน–หักกำไร แสดงเฉพาะหน้าแดชบอร์ดแอดมิน `/admin-dashboard/` เท่านั้น (ไม่โชว์หน้าร้าน/ลูกค้า ไม่ส่งผ่าน API สาธารณะ)** พร้อมแถบเตือน · **แอดมินแก้ชื่อวัตถุดิบ/ราคา/สัดส่วน/กล่อง-ถุง/ค่าส่งได้ที่ `/admin-dashboard/cost-assumptions/`** (models ใหม่ `AssumedIngredient` + `AssumedCostSetting` migration `0028`; `cost_model.py` อ่านจาก DB มีปุ่มคืนค่าตั้งต้น; แก้แล้วคำนวณใหม่ทันที) · **25 Nov 2026 เพิ่ม**: migration `0029` สร้าง `CostAssumptionAudit` (เก็บใคร/เมื่อไหร่/ค่าเก่า→ใหม่ ของทุกการเพิ่ม-แก้-ลบ-คืนค่า) + custom permission `products.can_edit_cost_assumptions` (ให้ผ่าน Group ใน `/admin/` — staff ที่ไม่มีสิทธิ์เข้า URL ตรงไม่ได้และไม่เห็นลิงก์/เมนู) + management command `seed_assumed_costs` สำหรับ deploy ครั้งแรก + ผลรวมสัดส่วน live แดงและ confirm ก่อนเซฟถ้าไม่ใช่ 100% · **ไม่ใช้ตาราง `Ingredient`/`ProductIngredient` ที่เคยเป็นข้อมูลผลิตจริงของร้าน** · รายละเอียดใน `docs/COST_PROFIT_ASSUMPTIONS.md`, `docs/TEST_CASES_AND_UAT.md` ข้อ 3.11/4.8, `docs/DEPLOYMENT_AND_DEMO.md`
- **OCR Verification** (EasyOCR):
  1. Check slip reuse via SHA256 hash
  2. Check bank/PromptPay keywords
  3. Amount must match order total (within 1฿)
  4. Slip date must be today or yesterday
  5. Auto-sets status to `paid` if all pass → LINE + email notify

## AI Model
- **Endpoint**: `https://generativelanguage.googleapis.com/v1beta/openai/chat/completions` (OpenAI-compatible, เรียกด้วย `requests`; non-streaming calls use a ThreadPoolExecutor watchdog for a hard deadline)
- **Client**: `products/_ai_client.py` เป็นจุดเดียวที่ติดต่อ AI. `create_admin_completion()` (non-streaming, ใช้โดย `analyze_reviews`) กับ `stream_customer_completion()` / `stream_admin_completion()` (streaming, ใช้โดยแชทลูกค้า/แอดมิน — yield ข้อความทีละชิ้นแทนที่จะรอครบก่อนค่อยตอบ)
- **Model**: ค่าเริ่มต้น **ลูกค้าและแอดมิน = `gemini-3.1-flash-lite`** (รันด้วย key แยกตามบทบาท: `GEMINI_API_KEY` / `GEMINI_ADMIN_API_KEY`) — วัดจริง 20 Nov 2026 เร็ว/เสถียรสุด: token แรก **1.39–2.22 วิ**, รวม **2.17–2.66 วิ** (เข้าเป้า 2–5 วิ/คำถาม) เทียบ `gemini-3.5-flash-lite` ที่แกว่ง 3.12–7.27 วิ และ `gemini-3.6-flash` ~52 วิ · `gemini-2.5-flash-lite` ใช้ไม่ได้แล้ว (Google ปิดให้ user ใหม่, 404) · override ได้ด้วย `GEMINI_CUSTOMER_MODEL` / `GEMINI_ADMIN_MODEL` · ถ้าโมเดลใช้ไม่ได้ (404) fallback ไป `GEMINI_FALLBACK_MODEL` (default `gemini-3.5-flash-lite`) · วัดความเร็วจริงได้ด้วย `python manage.py benchmark_ai --run`
- **Fallback สามทาง (อัปเดต 23 Nov 2026)**: `_candidate_pairs()` สร้างลำดับ `(model, key)` = key หลัก → key อื่น → โมเดลสำรอง (`GEMINI_FALLBACK_MODEL`) ทั้ง 2 key · `_stream_from_candidates()` / `_completion_from_candidates()` ลองต่อเนื่องเฉพาะตอนยังไม่มี chunk ออกไป (กันคำตอบซ้อนถ้า stream ไปแล้วค่อย error) · โมเดลที่เจอ 503/high demand/404 ถูก mark down ใน LocMemCache 300 วิ (`ai:model_down:<model>`) → ข้อความถัดไปข้ามไปใช้โมเดลสำรองทันที (วัดจริง call แรก 6.08s เพราะลอง 3.1 สอง key, call ที่สอง 2.58s เพราะข้าม 3.1 แล้ว) · ใช้ได้ทั้งลูกค้า/แอดมิน/วิเคราะห์รีวิว
  - ลูกค้าเดิม: key หลัก → 429/quota → ยืม key แอดมิน — **ปัญหาเก่าคือถ้าโมเดลหลัก 503 ทั้ง 2 key จะไม่มี fallback โมเดล → ทุกคำถามตอบไม่ออก** (พบจริง 21:27 น.) แก้แล้วด้วยลำดับด้านบน
  - แอดมินเดิม: key แอดมิน + 3.1-flash-lite → 429/quota/404 → key หลัก + 3.5-flash-lite/โมเดลสำรอง (`create_admin_completion` / `stream_admin_completion`)
- **Thinking model fix**: ทุก request ส่ง `reasoning_effort: "minimal"` (gemini-3.x คิดก่อนตอบ ถ้าไม่ cap จะกิน token จนตอบว่าง) · **วัดจริง 20 Nov 2026 ด้วย key จริง (คำถามภาษาไทยเดียวกัน):** `gemini-3.1-flash-lite` token แรก **1.39–2.22 วิ / รวม 2.17–2.66 วิ**; `gemini-3.5-flash-lite` 3.12–7.27 วิ / รวม 4.05–8.38 วิ (แกว่งตามโหลด); `gemini-3.6-flash` 52.69 วิ / รวม 54.80 วิ · `gemini-2.5-flash-lite` ได้ 404 (ปิดให้ user ใหม่) · ต้นตออาการ "รอแล้วตอบทีเดียว/ตอบว่าง" ที่แท้จริงคือ payload ขาด `"stream": true` (API ตอบ JSON ก้อนเดียว) — แก้แล้วใน `_stream_post()` + มี regression test · ตั้ง `GEMINI_REASONING_EFFORT=` (ว่าง) ได้ถ้าโมเดลไม่รองรับพารามิเตอร์นี้
- **Streaming**: `/ai/chat/` และ `/admin-dashboard/ai-chat/api/` ตอบเป็น `StreamingHttpResponse` (Server-Sent Events: `{"type":"meta"|"chunk"|"done"}` ต่อบรรทัด `data: ...\n\n`) แทนการรอ AI ตอบครบก่อนส่ง — ฝั่งลูกค้าใช้ `meta.cart_added` แจ้งว่ามีการเพิ่มสินค้าลงตะกร้าจากข้อความหรือไม่ หน้าแชท (`products/templates/products/base.html`, `products/admin/base_admin.html`, `products/admin/admin_chat.html`) อ่านผ่าน `fetch().body.getReader()` แล้วต่อข้อความสดๆ ทีละ chunk. ยืนยันแล้วว่า Django dev server (`runserver`) ส่ง chunk จริงแบบ real-time ไม่ได้ buffer ทั้งก้อน (ทดสอบด้วย byte-level read — ปัญหาที่ดูเหมือน buffer ตอนแรกเป็นเพราะ client test script ใช้ `iter_lines()` ที่รอ 512 ไบต์ก่อนถึงจะคืนค่า ไม่ใช่ปัญหาที่ server หรือ browser)
- **IPv6 stall fix (23 Nov 2026)**: เครื่องนี้ DNS คืน IPv6 8 ตัวของ `generativelanguage.googleapis.com` แต่ ping -6 ไม่ได้เลย → requests/urllib3 ลองทีละตัว 10s = ~80s ก่อน fallback IPv4 (log จริง: `AI stream stalled for over 100s`) · `config/network.py` Override `urllib3.util.connection.allowed_gai_family → socket.AF_INET` เรียกจาก `config/settings.py` หลัง `load_dotenv()` · ตั้ง `FORCE_IPV4=0` ใน `.env` ได้ถ้าโฮสต์มี IPv6 จริง · วัดหลังแก้: tcp connect 0.094s, invalid-key HTTP 0.578s (ก่อน 80.1s / 80.7s) · มีผลกับทุก outbound request (Gemini/LINE/OAuth) ไม่ใช่แค่ AI
- **Timeout**: connect 10s / read 60s ต่อ chunk / **hard deadline 100s** สำหรับ non-streaming call (`_HARD_DEADLINE` ใน `_ai_client.py`) / streaming รอ token แรกได้ถึง 100s แล้วจำกัดช่องว่างระหว่าง chunk 20s (`_STREAM_NEXT_TIMEOUT`) — watchdog กัน hang ถาวร เมื่อ timeout = RuntimeError → caller ส่งข้อความ "โทร 083-440-8596" (หมายเหตุ: เอกสารเก่าบางที่เขียน 90s เป็นค่าก่อนหน้านี้ ค่าปัจจุบันในโค้ดคือ 100s)
- **Quota free tier**: ~250–1,500 req/วัน/key (รีเซ็ต 14:00 น. เวลาไทย), ~10 req/นาที · Pro models ต้องใส่บัตร (ไม่มีฟรีแล้ว 2026)
- **Customer Chat**: menu lookup, order tracking (own orders only, incl. "latest order"), add to cart via text (regex-parsed from raw message — NOT AI-driven, so prompt injection can't manipulate cart/orders), **คู่มือการใช้แป้ง**
- **คำตอบค่าจัดส่งเป็นกันเอง (23 Nov 2026)**: `_build_system_prompt()` เปลี่ยนบุคลิกจาก "ผู้ช่วย AI" เป็น "พนักงานร้านที่แชทอยู่" (ห้ามพูด ตามระบบ/ตามข้อมูล/ฉันเป็น AI, ใช้ ครับ/ค่ะ) และกฎข้อ 8 บังคับให้บอกข้อมูลสำคัญครบทุกครั้ง — ส่งทั่วประเทศ/ไม่แยกจังหวัด, 4 ขั้น (75/95/120/ฟรีที่ 50 ถาด), ตัดรอบ 09:00, รอบส่ง 14:30-15:30, แจ้งเลขพัสดุ — พร้อมชวนไปสู่ส่งฟรีแบบนุ่ม ๆ แล้วตามด้วย "สั่งกี่ถาดก็ได้ ไม่บังคับ" · canned reply ใน `_build_canned_replies()` ก็เขียนใหม่ให้ตรงกัน + ขยาย regex ให้จับ "ส่งฟรีไหม/จัดส่งกี่บาท/ส่งต่างจังหวัด/ส่งทั่วประเทศ" → ตอบทันทีไม่กินโควตา Gemini (มี 2 regression test)
- **Admin Chat**: sales stats (+ ยอดขายแยกตามสินค้า), order lookup (any order — staff only, by id/phone/status/date), customer search by name, full product catalog + prices, coupon list + usage, review/rating summary, **แบ่งรอบผลิต ~11,000g ±100** (deterministic จาก `production_plan.py` ไม่ให้ LLM คำนวณเอง)
- **Features**: review sentiment analysis (comments truncated to 300 chars + injection-defense instruction before reaching the prompt), **แนะนำสินค้าสำหรับแม่ค้า/ร้านอาหาร**
- **Abuse protection**: rate limiting (see table above, keyed per-user not IP), 500-char message cap, prompt-injection defense instructions in all 3 system prompts (customer chat, admin chat, review analysis) — see `products/ai_views.py`, `products/ai_customer.py`, `products/ai_admin.py`

## Responsive Design
- **Breakpoints**: 4 tiers (≤576px / 577-768px / 769-992px / 993-1200px)
- **Mobile**: product cards stack, tables become card layout, hero/buttons shrink, touch targets ≥36px, font-size forced 16px on inputs (iOS fix)
- **Images**: `loading="lazy"` on all product images
- **Admin**: sidebar becomes horizontal scroll on mobile, admin chat widget responsive
- **Floating UI**: cart button (48px, hidden on `/accounts/*`), chatbot widget (300px), admin chat — all shrink on small screens
- **Minimal UI (20 Nov 2026, ปรับรอบ 2 ตาม feedback)**: design token ท้าย `products/static/css/style.css` — พื้นหลังขาวนวล `#FFFDF9` (ไม่เหลือง/ไม่หมอก), accent แดงมะเขือเทศ `#E23E28` + `#C22F1C`, ตัวอักษรถ่าน `#1F1B18`, muted `#5F574F` (เข้มขึ้นเพื่อคอนทราสต์), ทอง `#D99A2B`, Border `#E4DBD0`; navbar ขาวมีเส้นขอบชัด, ปุ่มทึบแดง/เขียวมีเงา 2px + focus ring ชัด, override `.text-muted` ของ Bootstrap ให้เข้มขึ้น, ปิด radial overlay ที่ทำให้ข้อความหม่น, การ์ดเส้นบาง 1px, footer แสดงชื่อ/ที่อยู่/เบอร์/ลิงก์แผนที่; ปิด popup แชทและ product tooltip ที่เด้งอัตโนมัติ (ลดการรบกวน) · บัสต์แคช CSS เป็น `?v=4`
- **Premium E-Commerce UI (20 Nov 2026, รอบ 3 — ตาม brief ใหม่)**: เปลี่ยน Design System เป็นโทนที่เจ้าของร้านระบุ: แดง `#C9252D` (ปุ่ม/โปร), ดำ `#252525` (Navbar/Footer), ครีม `#FFF9F0` (พื้นหลัง), เหลือง `#F6C445` (ราคา/จุดเด่น), การ์ดขาว · ฟอนต์ Kanit + Prompt · navbar ดำมีโลโก้/ค้นหา/ตะกร้าพร้อม badge (ไม่แสดงเมนูหมวดหมู่ — เจ้าของร้านแจ้งว่าขายแค่แป้งพิซซ่า) · `home.html` เขียนใหม่เป็น Hero เต็มพื้นที่ (ภาพ `products/static/images/hero-pizza.svg` ที่เขียนขึ้นเอง เพราะ image generation ใช้ credential ไม่ได้), 3 section สินค้า (โปร/ขายดี/มาใหม่), Promo strip, Features, ติดต่อร้าน · แยกการ์ดสินค้าเป็น `products/partials/product_card.html` (ใช้ราคา/คะแนน/ป้ายจาก DB จริง ไม่สร้างรีวิวหรือส่วนลดปลอม) · `product_list.html` ใช้ Design System เดียวกัน (ค้นหา/เรียงลำดับ/โปรโมชั่น ไม่มีตัวกรองหมวดหมู่) · migration `0027_seed_catalog_categories` เปลี่ยนเป็น no-op (ไม่ seed หมวดหมู่ตัวอย่าง) · บัสต์แคช CSS เป็น `?v=5`
- **แดชบอร์ดการ์ด-stat กดได้ (20 Nov 2026)**: เปลี่ยน `.stat-card-modern` ใน `products/admin/dashboard.html` จาก `<div>` เป็น `<a class="stat-card-modern ap-stat-link">` ทั้ง 4 ใบ — ออเดอร์วันนี้ → `admin_order_list`, รายได้วันนี้ → `href="#chartCard"` + `onclick="switchChart('revenue')"` (เพิ่ม `id="chartCard"` ที่การ์ดกราฟ), รอตรวจสลิป → `admin_order_list?status=pending`, สินค้าทั้งหมด → `admin_product_list` · CSS `ap-stat-link` อยู่ใน `{% block extra_css %}` ของหน้านั้น (ไม่ต้องบัสต์แคช style.css) · ทดสอบด้วย staff user ชั่วคราวแล้วลบทิ้ง: dashboard 200 และ href ทั้ง 4 ตัวตรงตามคาด
- **เพื่อนพิซซ่าแทนหุ่นยนต์แชทบอท (20 Nov 2026)**: เปลี่ยนไอคอน 🤖/ข้อความ "ตอบโดย AI"/"ผู้ช่วย" เป็น Avatar การ์ตูนชิ้นพิซซ่ามีหน้า `products/static/images/chat-buddy.svg` ใช้กับปุ่มลอย, หัวหน้าต่างแชท, Welcome Popup และไอคอนข้างข้อความ bot · ใส่ keyframe `apBuddyBob` ให้ตัวละครเด้ง/เอียงตลอดเวลา, hover ปุ่มเร่งจังหวะและหมุนตัว, bot bubble มี Avatar คู่ข้อความ · ปรับสีปุ่มลอยเป็นครีมขอบแดงตาม Design System · ลบ `<i id="chatIcon">` (เช็กแล้วไม่มี JS อ้างถึง) · ใช้ `{% static %}` ใน `<style>` ได้เพราะเป็น template ไม่ใช่ไฟล์ CSS · `collectstatic` แล้ว
- **ไม่แสดงคูปองส่วนลด (20 Nov 2026)**: ลบช่องกรอกรหัสส่วนลด/แถวแสดงส่วนลด/JS `checkCoupon()` ใน `checkout.html`, ปุ่มและข้อความแนะนำคูปองในแชท (`base.html`), แถวส่วนลดใน `order_detail.html` และ `invoice.html` · backend (`Coupon`, `validate_coupon`, การคำนวณใน checkout และ AI chat) ยังอยู่เพื่อไม่ให้ข้อมูล/ประวัติออเดอร์เดิมเสียหายและชุดทดสอบยังผ่าน — ไม่มี UI ให้ลูกค้าใช้คูปองอีกต่อไป
- **ไม่แสดงหมวดหมู่สินค้า (20 Nov 2026)**: ลบ dropdown หมวดหมู่ใน Navbar, Sidebar/ชิปหมวดหมู่หน้าแรก, pills/ตัวกรอง `?cat=` ในหน้ารายการสินค้า, คอลัมน์หมวดหมู่ในตาราง Admin และฟอร์มเลือกหมวดหมู่ตอนเพิ่ม/แก้สินค้า · `shop_info` ไม่ได้ส่ง `categories` แล้ว · ข้อมูล `Category` ใน DB ยังอยู่ (ไม่ลบทิ้ง) แต่ไม่แสดงผลที่หน้าใด ๆ
- **เพิ่มหัวข้อแฟรนไชส์ (23 Nov 2026)**: `home.html` มี section `#franchise` แพ็กเกจ **15,900 บาท** (ขายในแบรนด์ Amazing / ตั้งชื่อร้านเองได้ / สูตร / เตาอบ 1 / ซอส 3 ขวด / อริกาโน่ 2 ขวด / ไม้พาย + ตะหลิว / แป้ง 5" 20 + M=7" 20 + เอว=9" 20 / ชีส 1 ก้อน / ป้ายไวนิล 1 แผ่น) · CTA ลิงก์ไป `#contact` · เพิ่ม `SHOP_OWNER_CONTACT` (settings/.env → context processor `shop_owner_contact`) แสดงในช่องทางติดต่อหน้าแรก + footer ทุกหน้า; ค่าเริ่มต้น = `SHOP_PHONE` (083-440-8596) เปลี่ยนได้ใน `.env` โดยไม่แตะโค้ด
- **ลบข้อมูลความลับด้านการผลิตออกทั้งหมด (20 Nov 2026)**: ตามนโยบายของเจ้าของร้านที่ไม่เปิดเผยรายละเอียดส่วนประกอบ/การผลิต จึงถอด UI, AI, view, URL และ template ที่เกี่ยวข้องออก รวมถึงฟังก์ชัน forecast ส่วนที่เกี่ยวข้อง; โมเดลและตารางใน DB ยังคงอยู่แต่ไม่มีทางเข้าถึงผ่านแอปแล้ว; และตัด test ที่เกี่ยวข้องออก 1 ตัว (98 → 97) ตามนโยบายความลับ
- **ข้อยกเว้น 23 Nov 2026**: เจ้าของร้านขอให้เพิ่มเฉพาะ "น้ำหนักแป้งต่อขนาด + แบ่งรอบผลิต ~11,000g ±100" กลับมา **เฉพาะแอดมินและ AI แอดมิน** (ไม่โชว์หน้าร้าน/ลูกค้า) ตามลำดับ Flash → ขนส่งอื่น/บขส → รับที่ร้าน และห้ามเหลือแป้งข้ามรอบ (รอบที่ต่ำกว่า 10,900g ให้แจ้งส่วนที่ขาด) — อยู่ใน `products/production_plan.py`
- **Security recheck**: `check --deploy` ผ่าน (ทดสอบด้วย `DJANGO_DEBUG=False` + domain placeholder — ต้องรันซ้ำกับ domain จริงตอน deploy) · เพิ่ม `CSRF_TRUSTED_ORIGINS` จาก env, `SESSION_COOKIE_HTTPONLY/SAMESITE=Lax`, `CSRF_COOKIE_HTTPONLY/SAMESITE=Lax`, `X_FRAME_OPTIONS=DENY`, `SECURE_CROSS_ORIGIN_OPENER_POLICY=same-origin` · แก้ XSS ในแชท/ mini-cart/ suggest (เคยใช้ `innerHTML` กับข้อความดิบจาก AI/DB → เปลี่ยนผ่าน `escapeHtml()`/`formatChatText()`) · ไม่มี `@csrf_exempt` ในโปรเจกต์

## Testing
- `python manage.py test accounts products` — **123/123 ผ่านใน 127.447s เมื่อ 25 Nov 2026**, Django `TestCase` (ตัด test ที่เกี่ยวข้องออก 1 ตัวตามนโยบายความลับของเจ้าของร้านเมื่อ 20 Nov 2026; จากเดิม 98 ตัว +6 test ของต้นทุน–กำไรเมื่อ 25 Nov 2026; exit code 1 ที่ PowerShell เคยแจ้งเกิดจากการจัดการ stderr ของ log warning ไม่ใช่ผลเทสต์ fail)
- DB user needs `CREATEDB` privilege (`ALTER ROLE pizza_user CREATEDB;` as postgres superuser) — Django creates a throwaway `test_pizza_db` per run
- Covers: coupon discount math consistency, AI order-lookup IDOR scoping, rate-limit burst/window behavior, disposable/duplicate email rejection, email-or-username login backend, Google OAuth account auto-connect, slip cleanup command, review-analysis injection defense
- AI tests use `unittest.mock.patch` on `create_admin_completion`/`get_client` — do NOT call the real Gemini API in tests (burns quota)
- `.env:14` `SHOP_HOURS` ถูกแก้จาก `8:00-22:00 น.` เป็น `15:00-23:00 น.` (ตรงกับ `settings.py` fallback, เอกสาร และคำตอบ FAQ ในแชท) — สาเหตุของ `CannedReplyTests.test_store_hours_question_matches` ที่เคย fail; หลังเปลี่ยน `.env` ต้อง restart server ก่อนมีผล
- วัด latency กับ key จริง (ใช้โควตา ต้องระบุ `--run`): `python manage.py benchmark_ai --run --model gemini-3.1-flash-lite` — พิมพ์เวลา token แรกกับเวลารวม; ใช้เปรียบเทียบกับ `gemini-3.5-flash-lite` / `gemini-3.6-flash` ก่อนตัดสินใจ

## Documentation (`docs/`)
- `FinalReport.md` (+ `.docx`) — consolidated final report chapters 1–5 (ที่มา/ทฤษฎี/ระบบที่พัฒนา/ผลทดสอบ/สรุป)
- `USECASE_ER_SPEC.md` — original use case + ER spec (source of truth), includes Mermaid/PlantUML source
- `UseCaseDescriptions.md` (+ `.docx`/`.pdf` exports) — standalone use case description doc, main flow step-by-step for all 15 use cases
- `Lab2_Requirements_Engineering.md` (+ `.docx`) — personality/persona, 21 user stories, acceptance criteria, backlog & sprint planning
- `Lab2_Product_Backlog.csv` — 21 stories พร้อมสถานะ (อัปเดตเป็น `Done` หลังระบบเสร็จ)
- `TEST_CASES_AND_UAT.md` (+ `.docx`) — test case matrix, ผลทดสอบอัตโนมัติ 123/123 (ตัด test ที่เกี่ยวข้อง 1 ตัวตามนโยบายความลับ), checklist UAT ที่ยังต้องทำด้วยคน
- `DEPLOYMENT_AND_DEMO.md` — checklist deploy, demo script และช่องกรอก URL/ผล deploy จริง (ยังไม่ได้ deploy)
- `AI_MECHANISM_SUMMARY.md`, `PAYMENT_VERIFICATION_SUMMARY.md` — ทำไมเลือก direct DB lookup แทน RAG และประวัติ Final Flow v1 ของ OCR
- `diagrams/UseCaseDiagram.drawio`, `diagrams/ERDiagram.drawio` — open at app.diagrams.net; generated via scripts, verified against `models.py` field-for-field
- `PROBLEMS_LOG.md` — debugging journal. **ต้นฉบับถูกลบโดยไม่ตั้งใจ; ไฟล์ปัจจุบันเป็นฉบับกู้คืนจากเอกสารที่ยังเหลืออยู่ (Groq→Cerebras→Gemini, thinking-model-empty-response, watchdog, OCR 4 รอบ, IDOR) — ถ้าเจอ backup เดิมควรแทนที่**
- `slides_progress_1.html` — **ต้นฉบับ/master** สไลด์รายงานคืบหน้า #1 (**11 สไลด์**, 1280×720, กด P พิมพ์ PDF) · 24 Nov 2026 เพิ่มสไลด์ที่ 5 “โครงที่วางไว้ก่อนลงมือพัฒนา” (Lab 1–3 + WBS/Gantt + traceability 21 stories → 9 งาน → 123 tests) + สไลด์ที่ 6 “ต้นทุน–กำไร (ข้อมูลสมมติ)” ตามที่อาจารย์แนะนำ · อัปเดตตัวเลข test 97→117→123 · **ถ้าเพิ่ม/ลบสไลด์ ต้องแก้ index hardcoded `idx!==8` ในสคริปต์ (ตำแหน่งสไลด์ Demo) ด้วย ไม่นั้นวิดีโอจะไม่ pause ตอนออกจากหน้า Demo**
- `Amazing_Pizza_Progress_Report_1_Canva.pptx` — export 16:9 (13.333×7.5 นิ้ว) จำลองสไลด์ HTML ด้วย **text box + shape ล้วน (266 text box)** เพื่อ import เข้า Canva แล้วแก้ไขได้ · สร้างด้วย `python-pptx` (ติดตั้งเพิ่มใน `.venv`) · **เป็น snapshot ไม่ได้ซิงก์อัตโนมัติ** — ถ้าแก้ HTML ต้อง regenerate ไฟล์นี้ใหม่ (Canva เปิด HTML โดยตรงไม่ได้)
- `COST_PROFIT_ASSUMPTIONS.md` — เอกสารค่าสมมติต้นทุน–กำไร: ประกาศแหล่งที่มาอย่างชัดเจน (อันไหนจริง/อันไหนสมมติ), ตารางราคาวัตถุดิบ/สูตร/กล่อง/ค่าขนส่ง, ตารางกำไรต่อขนาด, ตัวอย่างออเดอร์ 10"×10 (รายได้ 395 − ต้นทุน 151.50 = กำไร 243.50, margin 61.65%) — ห้ามอ้างว่าเป็นข้อมูลจากร้าน

## Dev Notes
- Run: `python manage.py runserver` (use `localhost:8000`, not `127.0.0.1:8000` — Google OAuth redirect URI is registered against `localhost` specifically)
- Migrations: `python manage.py migrate` — accounts: 9 migrations, products: 29 migrations (`0027` seed catalog, `0028` ตารางค่าสมมติ, `0029` audit + permission), plus `django-allauth`'s own (`account`, `sites`, `socialaccount` — auto-applied, not app-specific)
- Static: `python manage.py collectstatic` (staticfiles/ is a build artifact — don't hand-edit, don't assume it's current without regenerating)
- Static files: `products/static/css/style.css`, `products/static/css/cart.css`, `products/static/css/js/main.js`, `products/static/css/js/cart.js` (real source — collectstatic copies these into `staticfiles/`)
- Cache-bust: `style.css?v=2` และ `cart.js?v=2` ใน `base.html` (กัน browser ใช้ cache เก่า)
- Admin site header: "Amazing Pizza Admin 🍕" (อ่านจาก `settings.SHOP_NAME`)
- PostgreSQL เท่านั้น (ไม่มี fallback SQLite — ต้องมี `DB_PASSWORD` ใน .env)
- No hardcoded secrets, no debug prints in production code
- Slip cleanup: `python manage.py cleanup_old_slips [--dry-run] [--days N]` — not scheduled automatically, set up Windows Task Scheduler if needed (see README)
- `products/slipok.py` — optional integration กับ SlipOK (เสียเงิน) ที่ยังไม่มี caller เรียกใช้ ระบบตรวจสลิปที่ใช้งานจริงคือ EasyOCR + Final Flow v1 ตาม `PAYMENT_VERIFICATION_SUMMARY.md`; เก็บไว้เป็นทางเลือกได้ หรือลบทิ้งถ้าไม่มีแผนใช้บริการนี้

## Code Conventions
- Templates in `products/templates/products/` and `products/templates/products/admin/`
- Use `@staff_member_required` for admin views
- Use `@require_POST` + CSRF for all state-changing endpoints (no GET mutations) — AI chat endpoints are NOT csrf_exempt (frontend sends `X-CSRFToken` via meta tag)
- All AJAX cart endpoints return JSON
- Messages use Thai language
- Session-based cart (no login required for browsing/cart) — this is intentional (standard e-commerce guest-checkout pattern), not a gap
- Logging: `logger = logging.getLogger(__name__)` at top of each file
- No hardcoded passwords/secrets
- Province validation against `THAI_PROVINCES` dict
- User-facing data must always be scoped to `request.user` where applicable (IDOR was found & fixed once in AI chat order lookup — re-check this pattern when adding new order/account-related views)
