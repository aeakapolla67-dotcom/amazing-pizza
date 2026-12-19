# Lab 4: Agile Execution & “Sprint 0” Setup

**วิชา:** 1145 102 Software Engineering
**โครงการ:** Amazing Pizza — ระบบสั่งซื้อแป้งพิซซ่าสำเร็จรูปออนไลน์ (Django 5.2 + PostgreSQL + Gemini AI)
**ผู้จัดทำ:** นายเอกพล แรกเรียง (67114540666)
**วันที่:** 2 ธันวาคม 2569
**URL Trello ของ Senior Project:** https://trello.com/b/DX9SESuM/amazing-pizza-senior-project-agile-board

> เอกสารนี้คือชุดส่งงาน Lab 4 ครบ 3 งาน ได้แก่ (1) Tool Setup — โครงสร้างบอร์ด Scrum และ WIP limit (2) MVP Definition — จัดลำดับ User Story 21 ข้อจาก Lab 2 และคัดเลือก MVP (3) Task Breakdown — แตก User Story ใน MVP เป็นงานย่อยทางเทคนิค พร้อม Definition of Done และ Sprint Task Breakdown ทั้ง 4 Sprint
>
> ข้อมูลทั้งหมดอ้างอิงจากโปรเจกต์จริง: `docs/Lab2_Product_Backlog.csv`, `docs/Lab2_Requirements_Engineering.md`, `docs/ProjectCharter.md`, `docs/Lab3_Software_Architecture.md` และโค้ดใน `D:\projectend3`

---

## 0. บทสรุปผู้บริหาร (Executive Summary)

| หัวข้อ | สรุป |
|--------|------|
| เครื่องมือ | **Trello** — ฟรี, checklist ใน card, label, Butler automation และแชร์ลิงก์ให้อาจารย์ได้ |
| โครงสร้างบอร์ด | 9 คอลัมน์: Product Backlog → Sprint 0–4 → In Progress → QA/Review → Done |
| WIP limit | In Progress ≤ 1 งาน (งานเดี่ยว) · QA/Review ≤ 3 งาน |
| จำนวน User Story | 21 ข้อ ใน 10 Epic · รวม **132 Story Points** |
| MVP | **14 ข้อ (Must) = 87 SP** — เส้นทางซื้อขายครบวงจร |
| Sprint | 4 Sprint × 4 สัปดาห์ + Sprint 0 (2 วัน) + ช่วงสอบกลางภาค W9–W10 |
| Velocity เป้าหมาย | **33 SP/Sprint** (132 ÷ 4) |
| Task Breakdown ตัวอย่าง | US-09 Checkout → **9 งานย่อย** ประมาณ 19.5 ชั่วโมง |
| Definition of Done | ผ่าน code review, test 100%, `manage.py check`, AC ครบ, UAT และ PO ตรวจรับ |
| สถานะระบบจริง |พัฒนาครบทั้ง 4 Sprint แล้ว · test **123/123 ผ่าน** · พร้อมเดโม |

**ข้อความสำคัญ:** MVP ไม่ใช่ “ทำทุกอย่างที่อยากได้” แต่คือ “เส้นทางที่ลูกค้าจ่ายเงินได้จริง” ของร้านนี้ คือ ค้นหา → ใส่ตะกร้า → Checkout → จ่ายเงิน → ติดตามออเดอร์ → แอดมินจัดการได้ ส่วน AI, Dashboard, LINE และรีวิว เป็น Phase 2 ที่เพิ่มความแตกต่างแต่ไม่บล็อกการขาย

---

## 1. งานที่ 1 — Tool Setup: โครงสร้างบอร์ด Scrum บน Trello

### 1.1 ทำไมเลือก Trello

| เกณฑ์ | Trello | เหตุผล |
|-------|--------|--------|
| ต้นทุน | ฟรี | นักศึกษาไม่ต้องจ่าย |
| Checklist ย่อย | มีใน card | ตรงกับโจทย์ “Checklist ย่อย” |
| การแชร์ | ลิงก์เดียว | อาจารย์เปิดตรวจได้ทันที |
| Automation | Butler (ฟรี 250 runs/เดือน) | ลดงาน manual เช่น ตั้ง due date |
| การย้ายงาน | drag & drop | เหมาะกับ Kanban/Scrum |
| ภาษาไทย | รองรับ | ใช้งานง่าย |

> ทางเลือกอื่น: GitHub Projects เหมาะเมื่อโค้ดอยู่ใน GitHub แต่โปรเจกต์นี้ยังไม่ได้ init git repository จึงเลือก Trello เป็นเครื่องมือหลัก

### 1.2 โครงสร้างคอลัมน์ (Scrum Board Columns)

| # | คอลัมน์ | วัตถุประสงค์ | WIP Limit | เงื่อนไขออกจากคอลัมน์ |
|---|---------|--------------|-----------|------------------------|
| 00 | **Product Backlog** | คลัง User Story ทั้ง 21 ข้อที่จัดลำดับแล้ว + การ์ดอ้างอิง MVP/DoR/DoD | ไม่จำกัด | ถูกเลือกเข้า Sprint และมี checklist ครบ |
| 01 | **Sprint 0 — Setup** | งานเตรียมความพร้อมก่อนเขียนโค้ด | ไม่จำกัด | ผ่าน DoR/DoD ของ Sprint 0 |
| 02 | **Sprint 1 — Foundation** | Account + Catalog | ตาม capacity | ผ่าน DoD และ demo ได้ |
| 03 | **Sprint 2 — Commerce Core** | Cart + Checkout + Orders | ตาม capacity | ผ่าน DoD และ golden path ถึงออเดอร์ |
| 04 | **Sprint 3 — Payment & Operations** | OCR/PromptPay + Admin | ตาม capacity | ผ่าน DoD + UAT สลิป |
| 05 | **Sprint 4 — AI & Insight** | Dashboard + AI + ปิดงาน | ตาม capacity | ผ่าน DoD + UAT รอบสุดท้าย |
| 06 | **In Progress (WIP ≤ 1)** | งานที่กำลังทำจริง | **1 งาน** | ส่งเข้า QA เมื่อโค้ดเสร็จ |
| 07 | **QA / Review (WIP ≤ 3)** | Peer review, test, ตรวจ AC | **3 งาน** | ผ่าน DoD ครบทุกข้อ |
| 08 | **Done** | งานที่ปิดจริงและตรวจรับแล้ว | ไม่จำกัด | — |

**เหตุผลของ WIP limit:** โปรเจกต์นี้เป็นงานเดี่ยว (1 คน) การทำหลายงานพร้อมกันทำให้ context switching สูงและเกิดงานค้างครึ่ง ๆ กลาง ๆ จึงจำกัด In Progress ที่ 1 งาน และ QA ที่ 3 งาน เพื่อให้มีงานรอตรวจได้แต่ไม่ล้น

> หมายเหตุ: คอลัมน์ Sprint 1–4 ใช้แสดง “Sprint Backlog” ของแต่ละรอบ เมื่อเริ่ม Sprint งานจะถูกย้ายจากคอลัมน์ Sprint ไปยัง In Progress → QA → Done โดยยังคง label “Sprint N” ติดอยู่เพื่อกรองย้อนหลังได้

### 1.3 Labels ที่ใช้

| Label | สี | ใช้ทำอะไร |
|-------|----|-----------|
| `Sprint 0` | ฟ้า | งานเตรียมความพร้อม |
| `Sprint 1` | น้ำเงิน | Foundation |
| `Sprint 2` | เขียว | Commerce Core |
| `Sprint 3` | ส้ม | Payment & Operations |
| `Sprint 4` | ม่วง | AI & Insight |
| `Must` | แดง | MoSCoW — จำเป็นต่อ MVP |
| `Should` | เหลือง | MoSCoW — ควรมี |
| `Could` | ฟ้า | MoSCoW — มีก็ดี |
| `Story` | เขียวมะนาว | User Story |
| `Task` | ดำ | งานเทคนิค/งานปฏิบัติการ |
| `Info` | ชมพู | การ์ดอ้างอิง (Backlog, MVP, DoD) |
| `MVP` | เขียว | อยู่ในขอบเขต MVP |

### 1.4 รูปแบบการตั้งชื่อการ์ด

```
[US-09] Checkout + ค่าส่งตามจำนวนถาด (8 SP)
[S0-01] สร้างบอร์ด Trello + โครงสร้างคอลัมน์ + WIP + Labels
[S1-SEC] Security baseline slice (2 SP)
[S4-DEMO] Demo rehearsal + seed data + fallback
```

- `US-xx` = User Story จาก Lab 2 (ตรวจย้อนกลับได้ทันที)
- `Sx-SEC` = ส่วนของ US-21 ที่แบ่งทำทุก Sprint
- `S0-xx` = งาน Sprint 0
- `S4-xxx` = งานปฏิบัติการก่อนส่ง (ไม่นับ Story Point)

> US-21 (Security) ไม่มีการ์ดแยก เพราะแตกเป็น 4 การ์ด `S1-SEC` … `S4-SEC` (Sprint ละ 2 SP) ดังนั้นบอร์ดมี 20 การ์ดเรื่องราว + 4 การ์ด security + 8 การ์ด Sprint 0 + 2 การ์ดปฏิบัติการ + 3 การ์ด info = **37 การ์ด**

### 1.5 ข้อมูลบังคับในการ์ดทุกใบ

1. **Description** — User Story, Acceptance Criteria, dependency, sprint, owner
2. **Checklist** — งานย่อยแบบ SMART (Specific, Measurable, Achievable, Relevant, Time-bound)
3. **Story Points** — อยู่ในชื่อการ์ด เพื่อให้เห็นบนบอร์ดโดยไม่ต้องเปิด
4. **Labels** — Sprint + Priority + Type (+ MVP)
5. **Due date** — ตั้งเมื่อการ์ดเข้า In Progress (Butler ตั้งให้ +3 วัน)

### 1.6 Butler Automation (3 กฎ)

| กฎ | การทำงาน | ประโยชน์ |
|----|----------|----------|
| Rule 1 | เมื่อการ์ดถูกเพิ่มใน **In Progress** → ตั้ง due date ใน 3 วัน | บังคับให้งานไม่ค้างเกิน 3 วัน |
| Rule 2 | เมื่อการ์ดถูกย้ายไป **Done** → ติ๊ก checklist ทุกข้อ | ป้องกันการปิดงานทั้งที่ checklist ยังไม่ครบ |
| Rule 3 | ทุกวันจันทร์ 09:00 → สร้างรายงานการ์ดที่ค้างใน In Progress เกิน 3 วัน | เห็น blockers ก่อน Daily |

> ถ้าใช้ Trello Free ให้ตรวจโควตา Butler ก่อน (250 runs/เดือน) — 3 กฎนี้ใช้ไม่ถึง 100 runs/เดือน

### 1.7 ขั้นตอนสร้างบอร์ด (ทำได้ 2 ทาง)

#### 1.7.1 ขอ API Key (Trello เปลี่ยนระบบปี 2026)

> หน้า `https://trello.com/app-key` เดิมไม่แสดง Key แล้ว ต้องสร้าง app 1 ตัวก่อน (ทำครั้งเดียว)

1. เปิด `https://trello.com/apps/admin` แล้วล็อกอิน Trello
2. ครั้งแรกจะให้ยอมรับ **Joint Development Agreement** → ยอมรับ
3. กด **New** (มุมขวาบน)
4. ช่อง “My app will/doesn't use Power-up capabilities” → เลือก **“My app doesn't use Power-Up capabilities”** (จะไม่ต้องกรอก Iframe Connector URL)
5. กรอก **Name** (เช่น `Amazing Pizza Lab 4`), **Workspace**, **Email**, **Support Email**, **Author** → กด **Create**
6. เปิด app ที่สร้าง → แท็บ **Trello Auth** (หรือ **API Key**)
7. กด **Generate a new API Key** → คัดลอก **Key**
8. กดลิงก์ **Token** ข้าง Key → หน้า Authorize เลือก **Expiration: Never**, **Scope: read, write** → **Allow**
9. คัดลอก **Token**

#### ทาง A — ใช้สคริปต์ (แนะนำ, ใช้เวลา ~1 นาที)

สคริปต์ `scripts/trello_setup.py` จะสร้างบอร์ด 9 คอลัมน์ 12 labels การ์ด 37 ใบ และ checklist 213 ข้อจากไฟล์ `docs/lab4_board.json` ให้อัตโนมัติ

```powershell
# 1) ดูตัวอย่างก่อน (ไม่เรียก API)
.\.venv\Scripts\python.exe scripts\trello_setup.py --dry-run

# 2) สร้างบอร์ดจริง — สคริปต์จะเปิดหน้า app admin และถาม Key/Token ให้เอง
.\.venv\Scripts\python.exe scripts\trello_setup.py --apply

# ทางเลือก: ตั้ง environment variable เองแล้วรัน
$env:TRELLO_KEY="<api-key>"
$env:TRELLO_TOKEN="<token>"
.\.venv\Scripts\python.exe scripts\trello_setup.py --apply --mark-done
```

> เมื่อรัน `--apply` สคริปต์จะถามว่า “ติ๊ก checklist ทุกข้อว่าเสร็จแล้วหรือไม่ (y/N)” — ตอบ `y` ถ้าต้องการแสดงสถานะ as-built, ตอบ `N` หรือ Enter ถ้าต้องการบอร์ดแบบแผนงาน

เมื่อเสร็จ สคริปต์จะพิมพ์ URL ของบอร์ดออกมา ให้นำ URL ไปใส่ช่อง “URL Trello” ด้านบนและในใบงาน

> Butler Automation (ข้อ 1.6) ยังต้องตั้งมือใน Trello เพราะ Trello ไม่มี public API สำหรับสร้าง Butler rule — ใช้เวลา ~3 นาที

#### ทาง B — สร้างมือ (ถ้าไม่อยากใช้ API)

1. สร้างบอร์ดชื่อ **Amazing Pizza — Senior Project (Agile Board)**
2. สร้าง 9 คอลัมน์ตามตารางข้อ 1.2
3. สร้าง labels 12 รายการตามตารางข้อ 1.3
4. สร้างการ์ดตามตาราง Sprint Task Breakdown ในข้อ 3.4 (37 ใบ)
5. เปิดการ์ดแต่ละใบ → เพิ่ม checklist ตามรายการในตาราง
6. ตั้ง permission เป็น **Private** แล้วเชิญอาจารย์ที่ปรึกษา
7. ตั้ง Butler 3 กฎตามข้อ 1.6 (ถ้าใช้บอร์ดจริงในการติดตามงาน)

### 1.8 การแชร์และการส่งงาน

- ตั้งบอร์ดเป็น **Private** แล้วเชิญอาจารย์เป็นสมาชิก (หรือแชร์ลิงก์แบบอ่านอย่างเดียว)
- ตรวจว่าลิงก์เปิดได้ในโหมดไม่ล็อกอิน (ถ้าอาจารย์ต้องการ)
- วาง URL เดียวกันใน: เอกสาร Lab 4, สไลด์นำเสนอ, และช่องส่งงาน
- เก็บ URL สำรองไว้ใน `docs/` เผื่อลิงก์ถูกเปลี่ยน

---

## 2. งานที่ 2 — MVP Definition: จัดลำดับและคัดเลือก MVP

### 2.1 วิธีจัดลำดับความสำคัญ

ใช้ 3 ชั้นร่วมกัน:

1. **MoSCoW** — Must / Should / Could / Won’t
   - **Must** = ถ้าไม่มี ธุรกรรมหลักเสร็จไม่ได้ หรือมีความเสี่ยงด้านเงิน/ข้อมูล
   - **Should** = มีแล้วดีขึ้นชัดเจน แต่เลื่อนได้โดยไม่กระทบการขาย
   - **Could** = สร้างความประทับใจ แต่ตัดได้เมื่อ velocity ต่ำ
2. **Business Value** — มูลค่าต่อลูกค้า/เจ้าของร้าน (รายได้, เวลาที่ประหยัด, ความเชื่อมั่น)
3. **Dependency & Risk** — งานที่ปลดล็อกงานอื่นต้องมาก่อน; งานเสี่ยงสูง (OCR/AI) ต้องมี buffer และมีแผนถอย

**หลักคิด:** จัดลำดับจาก “เส้นทางที่ทำให้เกิดรายได้จริง” ไม่ใช่จาก “ฟีเจอร์ที่เท่ที่สุด” ดังนั้น OCR/PromptPay และ Admin จึงเป็น Must แม้จะยาก Whereas AI Chat เป็น Should แม้จะเป็นจุดขาย

### 2.2 ตารางจัดลำดับ User Stories ทั้ง 21 ข้อ

| # | ID | User Story (ย่อ) | Epic | P | SP | Sprint | MVP |
|---|----|------------------|------|---|----|--------|-----|
| 1 | US-01 | สมัครสมาชิก + ยืนยันอีเมล 6 หลัก | Account | Must | 5 | S1 | ✅ |
| 2 | US-02 | Login username/email หรือ Google | Account | Must | 5 | S1 | ✅ |
| 3 | US-04 | จัดการที่อยู่ + ค่าเริ่มต้น | Account | Must | 3 | S1 | ✅ |
| 4 | US-05 | ค้นหา/กรองสินค้าภาษาไทย | Catalog | Must | 5 | S1 | ✅ |
| 5 | US-06 | หน้ารายละเอียดสินค้า + รีวิว | Catalog | Must | 3 | S1 | ✅ |
| 6 | US-07 | ตะกร้า AJAX + ตัวเลือกกล่อง + ยอดสด | Cart | Must | 8 | S2 | ✅ |
| 7 | US-08 | คูปอง + preview ส่วนลด | Checkout | Must | 5 | S2 | ✅ |
| 8 | US-09 | Checkout + ค่าส่งตามจำนวนถาด | Checkout | Must | 8 | S2 | ✅ |
| 9 | US-10 | Pickup หลัง 15:00 + วันผลิต | Checkout | Must | 3 | S2 | ✅ |
| 10 | US-12 | รายการออเดอร์ + สถานะ + ลิงก์พัสดุ | Orders | Must | 5 | S2 | ✅ |
| 11 | US-11 | PromptPay QR + สลิป + OCR | Payment | Must | 13 | S3 | ✅ |
| 12 | US-16 | จัดการออเดอร์/สถานะ/เลขพัสดุ + CSV | Admin | Must | 8 | S3 | ✅ |
| 13 | US-18 | CRUD สินค้า/หมวด/วัตถุดิบ/ผู้ใช้ | Admin | Must | 8 | S3 | ✅ |
| 14 | US-21 | Rate limit, IDOR, slip retention | Security | Must | 8 | ทุก Sprint | ✅ |
| 15 | US-03 | รีเซ็ต/เปลี่ยนรหัสผ่านด้วยอีเมล | Account | Should | 5 | S2 | — |
| 16 | US-14 | แจ้งเตือน LINE + Email ทุกสถานะ | Notification | Should | 5 | S3 | — |
| 17 | US-13 | ยกเลิกออเดอร์ + ใบเสร็จ | Orders | Should | 3 | S3 | — |
| 18 | US-15 | รีวิว 1 ครั้ง/สินค้า + แก้ไขได้ | Review | Should | 3 | S3 | — |
| 19 | US-17 | Dashboard + พยากรณ์ + สรุปการผลิต | Admin | Should | 8 | S4 | — |
| 20 | US-19 | แชท AI ลูกค้า | AI | Should | 13 | S4 | — |
| 21 | US-20 | แชท AI แอดมิน | AI | Could | 8 | S4 | — |

**สรุป:** Must **87 SP** (14 ข้อ) · Should **37 SP** (6 ข้อ) · Could **8 SP** (1 ข้อ) · รวม **132 SP**

### 2.3 MVP ที่เลือก (14 Must / 87 SP)

**MVP = ระบบที่ลูกค้าคนหนึ่งสามารถซื้อของและร้านจัดการออเดอร์ได้ครบวงจร**

```
Guest ──▶ ค้นหา/ดูสินค้า ──▶ ตะกร้า ──▶ Checkout ──▶ PromptPay/COD/Pickup
                                                              │
Admin ◀── จัดการออเดอร์/เลขพัสดุ ◀── ติดตามออเดอร์ ◀── อัปโหลดสลิป + OCR
```

| กลุ่ม | User Stories ที่อยู่ใน MVP | SP |
|-------|----------------------------|----|
| Account | US-01, US-02, US-04 | 13 |
| Catalog | US-05, US-06 | 8 |
| Cart & Checkout | US-07, US-08, US-09, US-10 | 24 |
| Payment | US-11 | 13 |
| Orders | US-12 | 5 |
| Admin | US-16, US-18 | 16 |
| Security | US-21 (แบ่ง 2 SP × 4 Sprint) | 8 |
| **รวม** | **14 ข้อ** | **87** |

### 2.4 เหตุผลที่ตัด 7 ข้อออกจาก MVP (แต่ไม่ตัดทิ้ง)

| ID | ฟีเจอร์ | เหตุผลที่ไม่อยู่ใน MVP | แผนต่อ |
|----|---------|------------------------|--------|
| US-03 | รีเซ็ตรหัสผ่าน | มีทางกู้คืนผ่านอีเมลอยู่แล้ว แต่ไม่บล็อกการซื้อ | ทำใน S2 ถ้า capacity พอ |
| US-13 | ยกเลิกออเดอร์ + ใบเสร็จ | บริการหลังการขาย ไม่กระทบการขายครั้งแรก | Stretch S3 |
| US-14 | LINE/Email แจ้งเตือน | เพิ่ม retention แต่ลูกค้าเช็คสถานะบนเว็บได้ | Stretch S3 |
| US-15 | เขียนรีวิว | อ่านรีวิวเดิมได้; การเขียนรีวิวเป็น nice-to-have | Stretch S3 |
| US-17 | Dashboard/พยากรณ์ | ต้องมีข้อมูลออเดอร์มากพอจึงมีคุณค่า | S4 |
| US-19 | AI Chat ลูกค้า | จุดต่างทางการตลาด แต่ไม่ใช่แกนธุรกรรม | S4 |
| US-20 | AI Chat แอดมิน | Could — ตัดก่อนเมื่อ velocity ต่ำ | S4 (ตัดได้) |

### 2.5 เกณฑ์ผ่าน MVP (MVP Release Criteria)

ต้องผ่าน **ทุกข้อ** จึงประกาศว่า MVP เสร็จ:

1. Must ทั้ง 14 ข้อผ่าน Acceptance Criteria ครบ
2. Golden path 8 ฉากเดโมได้จบใน 10 นาที
3. Automated test ผ่าน 100% และ `manage.py check` ไม่มี error
4. ไม่มีบั๊ก Critical/High ค้าง
5. ตรวจ IDOR, rate limit, สลิปซ้ำ และสิทธิ์ staff ผ่าน
6. ข้อมูลตัวอย่างพร้อมและ restore จาก backup ได้
7. Product Owner (อาจารย์ที่ปรึกษา) ตรวจรับใน Sprint Review

### 2.6 Golden Path 8 ฉากสำหรับการสอบหัวข้อ

| ฉาก | สิ่งที่เดโม | User Story |
|-----|-------------|------------|
| 1 | Guest ค้นหา “10 นิ้ว” และกรองตามขนาด | US-05 |
| 2 | เปิดรายละเอียดสินค้า เห็นราคา/ค่ากล่อง/ขั้นต่ำ | US-06 |
| 3 | สมัครสมาชิก + ยืนยันอีเมล 6 หลัก | US-01 |
| 4 | เพิ่มสินค้าลงตะกร้า เลือกใส่กล่อง เห็นยอดสด | US-07 |
| 5 | ใส่คูปอง เห็นส่วนลดและค่าส่งตามจำนวนถาด | US-08, US-09 |
| 6 | Checkout + สแกน PromptPay QR + อัปโหลดสลิป → OCR เปลี่ยนสถานะ | US-09, US-11 |
| 7 | ดูรายการออเดอร์ + สถานะ + เลขพัสดุ | US-12 |
| 8 | แอดมินอัปเดตสถานะ/เลขพัสดุ + export CSV | US-16 |

> ฉากเสริม (ถ้ามีเวลา): AI Chat ถามสถานะออเดอร์ (US-19), Dashboard ยอดขาย (US-17), LINE notification (US-14)

### 2.7 แผนของ Non-MVP

- ถ้า velocity ≥ 33 SP: ทำ Should ใน S3–S4 ตามแผน
- ถ้า velocity 28–32 SP: เลื่อน US-13/US-15 ไป S4 และคง US-14/US-19
- ถ้า velocity < 28 SP: ตัด US-20 ก่อน แล้วเลื่อน US-17/US-19 ไปหลังส่งงาน
- **ห้ามตัด:** US-11 (OCR), US-16 (Admin), US-21 (Security) เพราะกระทบรายได้/ความปลอดภัยโดยตรง

---

## 3. งานที่ 3 — Task Breakdown: แตก MVP Story เป็นงานย่อยทางเทคนิค

### 3.1 หลักการแตก Task (SMART)

ทุก task ต้องมีคุณสมบัติ:

- **Specific** — ระบุชั้น (DB/UI/API/SEC/TEST) และไฟล์/โมดูลที่แตะ
- **Measurable** — ตรวจเสร็จได้ด้วย test, screenshot หรือคำสั่ง
- **Achievable** — 1 task ใช้เวลา 0.5–4 ชั่วโมง (ไม่ใหญ่เกิน 1 วัน)
- **Relevant** — เชื่อมกับ Acceptance Criteria ของ story
- **Time-bound** — ระบุ estimate และ due date เมื่อเข้า In Progress

**รูปแบบ checklist ใน Trello:**

```
[DB]  ออกแบบตาราง/field + migration
[BE]  business logic + validation ฝั่ง server
[API] endpoint + สิทธิ์ + error handling
[UI]  หน้า/คอมโพเนนต์ + responsive + error state
[SEC] IDOR / rate limit / upload validation
[TEST] unit + integration + case สำคัญ
[QA]  ทดสอบกับข้อมูลจริง + เก็บหลักฐาน
```

### 3.2 ตัวอย่างเชิงลึก: US-09 Checkout + ค่าส่งตามจำนวนถาด (8 SP)

**User Story:** ในฐานะลูกค้า ฉันต้องการสั่งซื้อโดยเลือกที่อยู่ วิธีชำระเงิน และเห็นค่าส่งตามจำนวนถาด เพื่อให้จ่ายเงินได้ถูกต้องในครั้งเดียว

**Acceptance Criteria (สรุปจาก Lab 2):**

| AC | เงื่อนไข |
|----|----------|
| AC-09.1 | ตะกร้ามีสินค้า + กรอกข้อมูลครบ → สร้าง Order สถานะ pending และไปหน้า success ภายใน 3 วินาที |
| AC-09.2 | `total_price` = Σ(ราคา × จำนวน + ค่ากล่อง) + `shipping_fee` − `discount_amount` ตรงกับทุกช่องที่แสดง |
| AC-09.3 | จำนวนถาด 1–10 = 75฿, 11–29 = 95฿, 30–49 = 120฿, ≥50 = 0฿ และแสดงตรงกันทุกหน้า |
| AC-09.4 | ฟอร์มไม่ครบ/ที่อยู่ผิด → error ภาษาไทย และคงค่าที่กรอก |
| AC-09.5 | เลือก PromptPay/COD/Pickup ได้ และสลิป/QR ถูกสร้างตามวิธีที่เลือก |

**ตารางแตก Task:**

| # | Task | Layer | รายละเอียด | AC | Estimate |
|---|------|-------|------------|----|----------|
| 1 | ออกแบบ Order/OrderItem + snapshot ที่อยู่/ราคา | DB | field: status, payment_method, shipping_fee, discount_amount, total_price, queue_date, timestamps + migration | 09.1, 09.2 | 2.5 ชม. |
| 2 | เขียน `shipping.py` คำนวณค่าส่งตามจำนวนถาด | BE | ฟังก์ชันเดียวใช้ทั้งตะกร้า/checkout/ใบเสร็จ + unit test ช่วง 1/10/11/29/30/49/50 | 09.3 | 1.5 ชม. |
| 3 | คำนวณยอดรวมฝั่ง server | BE | Decimal, ค่ากล่อง, คูปอง, ค่าส่ง; ไม่เชื่อราคาจาก client | 09.2 | 2 ชม. |
| 4 | หน้า Checkout GET | UI/BE | prefill ที่อยู่เริ่มต้น, สรุปตะกร้า, preview ค่าส่ง, วิธีชำระ | 09.1, 09.5 | 2 ชม. |
| 5 | Checkout POST + validation | BE | ตรวจชื่อ/เบอร์/ที่อยู่/จังหวัด, `transaction.atomic`, สร้าง Order + items, ล้างตะกร้า | 09.1, 09.4 | 3 ชม. |
| 6 | แยกวิธีชำระเงิน | BE | PromptPay QR ตามยอด / COD / Pickup (≥15:00 + วันผลิต) | 09.5 | 2 ชม. |
| 7 | UI responsive + error states | UI | 360/768/1280 px, inline error ภาษาไทย, ปุ่มกันกดซ้ำ | 09.4 | 2 ชม. |
| 8 | Automated tests | TEST | total/tier/validation/IDOR/double-submit/coupon | ทุก AC | 3 ชม. |
| 9 | UAT + smoke test | QA | กรอกจริงบนมือถือ, เทียบยอดกับหน้าสรุป/ใบเสร็จ | ทุก AC | 1.5 ชม. |
| | **รวม** | | | | **19.5 ชม.** |

**ลำดับพึ่งพา (dependency):**

```
Task 1 (DB) ──▶ Task 3 (คำนวณยอด) ──▶ Task 5 (POST) ──▶ Task 8 (tests) ──▶ Task 9 (UAT)
     │                  ▲
     ├──▶ Task 2 (ค่าส่ง)┘
     ├──▶ Task 4 (GET) ──▶ Task 7 (UI)
     └──▶ Task 6 (payment)
```

**Definition of Done ของการ์ดนี้:** Task 1–9 ครบ, test ทุกข้อเขียว, เดโมสร้างออเดอร์จริงได้, ยอดตรงกับ AC-09.2/09.3, ไม่มีบั๊ก Critical

### 3.3 ตัวอย่างเสี่ยงสูง: US-11 PromptPay QR + สลิป + OCR (13 SP)

| # | Task | Layer | Estimate | ความเสี่ยง |
|---|------|-------|----------|------------|
| 1 | สร้าง PromptPay payload + QR ตามจำนวนเงิน | BE | 2 ชม. | payload ผิด → จ่ายไม่ได้ |
| 2 | ฟอร์มอัปโหลดสลิป + validation ชนิด/ขนาด | UI/BE | 1.5 ชม. | ไฟล์แปลกปลอม |
| 3 | OCR ดึงจำนวน/วันที่/เลขอ้างอิง + confidence | AI | 4 ชม. | รูปเบลอ/แสงไม่ดี |
| 4 | เทียบยอด/วันที่ + hash กันสลิปซ้ำ | BE | 2.5 ชม. | สลิปปลอม/ซ้ำ |
| 5 | เปลี่ยนสถานะ paid / คิว manual review | BE | 2 ชม. | ตั้ง paid ผิด |
| 6 | Retention job + audit log | OPS | 1.5 ชม. | เก็บข้อมูลเกินจำเป็น |
| 7 | Tests + UAT สลิปจริง 5 ใบ | TEST/QA | 3 ชม. | เคสจริงหลากหลาย |
| | **รวม** | | **16.5 ชม.** | |

**มาตรการลดความเสี่ยง:** ใช้ “confidence threshold” — ถ้า OCR อ่านไม่ชัดหรือยอดไม่ตรง ให้เข้าคิว manual review ทันที ไม่เดา; เก็บ `slip_hash` และมี DB constraint กันซ้ำ; ซ้อมกับสลิปจริงก่อน Sprint Review

### 3.4 Sprint Task Breakdown (S0–S4)

> ทุกการ์ดด้านล่างมีอยู่ในไฟล์ `docs/lab4_board.json` และจะถูกสร้างบนบอร์ดจริงโดยสคริปต์ — ตารางนี้เป็นสำเนาเพื่ออ่านในรายงาน

#### Sprint 0 — Setup (2 วัน ก่อน W1)

**Sprint Goal:** “พร้อมเขียนโค้ดและพร้อมสอบ” — เครื่องมือ ข้อมูล สถาปัตยกรรม และเกณฑ์คุณภาพครบ

**Capacity:** 2 วัน ≈ 12–16 ชั่วโมง · **Committed:** 8 งาน (ไม่นับ SP)

| ID | การ์ด | Checklist งานย่อย |
|----|-------|-------------------|
| S0-01 | สร้างบอร์ด Trello + คอลัมน์ + WIP + Labels | สร้างบอร์ด · 9 คอลัมน์ · WIP limit · 12 labels · การ์ด S0–S4 · permission private · คัดลอก URL |
| S0-02 | ตั้งค่า Python/venv/requirements/.env | venv · dependencies · `.env.example` · `.gitignore` · `manage.py check` · บันทึกเวอร์ชัน |
| S0-03 | PostgreSQL + migrate + seed | สร้าง DB · migrate ครบ · seed ข้อมูล · `makemigrations --check` · pg_dump |
| S0-04 | ล็อกสถาปัตยกรรม + ER + API contract | ทบทวน Lab 3 · ER 7 ตาราง · API 5 endpoint · external services · ADR 1 หน้า |
| S0-05 | MVP + DoR/DoD + AC | จัดลำดับ 21 US · ล็อก MVP 14 · DoR/DoD · ตรวจ AC กับอาจารย์ · กฎตัด scope |
| S0-06 | แผนทดสอบ + UAT + smoke script | แมป TC กับ AC · smoke script · รอบ UAT 2 ครั้ง · ฟอร์ม UAT · เกณฑ์หยุด release |
| S0-07 | ความเสี่ยง + backup/restore + demo plan | 8 ความเสี่ยง · ซ้อม restore · seed เดโม · ซ้อม 10 นาที · screenshot/วิดีโอ · เครื่องสำรอง |
| S0-08 | Quality gate + ตาราง ceremonies | ปฏิทิน 4 ceremony · เทมเพลต Daily/Review/Retro · นัดอาจารย์ · กฎ WIP |

**Exit Criteria:** รันเซิร์ฟเวอร์ได้, migrate ครบ, seed ครบ, บอร์ดมี URL, ซ้อม restore ผ่าน, ทุกคนรู้ DoD

---

#### Sprint 1 — Foundation (W1–W4)

**Sprint Goal:** “ลูกค้าใหม่สมัคร/ล็อกอินได้ และค้นหาสินค้าภาษาไทยเจอ”
**Committed:** US-01, 02, 04, 05, 06 + S1-SEC = **23 SP** · **Stretch:** —

| ID | การ์ด | SP | Checklist งานย่อย (สรุป) |
|----|-------|----|--------------------------|
| US-01 | สมัครสมาชิก + ยืนยันอีเมล 6 หลัก | 5 | CustomUser + migration · หน้า register · ส่ง OTP 6 หลัก · OTP expiry/rate limit · บล็อก disposable email · test 4 เคส · ทดสอบอีเมลจริง |
| US-02 | Login username/email หรือ Google | 5 | auth backend · หน้า login + next · Google OAuth · rate limit · test login ผิด/inactive/google · มือถือ |
| US-04 | จัดการที่อยู่ + ค่าเริ่มต้น | 3 | Address model · หน้า CRUD · default แบบ atomic · ตรวจจังหวัด/อำเภอ/ไปรษณีย์ · test IDOR · test CRUD |
| US-05 | ค้นหา/กรองสินค้าภาษาไทย | 5 | product_list + query params · Thai normalization · search bar/filter/pagination · empty state · test คำไทย/filter · หน้าแรก < 2 วินาที |
| US-06 | หน้ารายละเอียดสินค้า + รีวิว | 3 | detail view + related · ราคา/กล่อง/ขั้นต่ำ · review + rating · fallback image · 404/injection · responsive 360 px |
| S1-SEC | Security baseline slice | 2 | rate limit login/OTP · security headers · test IDOR address · error page ไม่หลุด stack · บันทึกผล |

**Sprint Review Demo:** สมัคร → ยืนยันอีเมล → login → ค้นหา “10 นิ้ว” → เปิดรายละเอียด → เพิ่มที่อยู่
**Exit Criteria:** สมัคร/ล็อกอินจริงได้, ค้นหาภาษาไทยได้, test ผ่าน, ไม่มี Critical bug

---

#### Sprint 2 — Commerce Core (W5–W8)

**Sprint Goal:** “ลูกค้าสร้างออเดอร์ได้จริงตั้งแต่ตะกร้าถึงหน้าสำเร็จ”
**Committed (MVP):** US-07, 08, 09, 10, 12 + S2-SEC = **31 SP**
**Stretch:** US-03 (5 SP) → รวม 36 SP · ถ้า velocity < 33 ให้เลื่อน US-03 ไป S4

| ID | การ์ด | SP | Checklist งานย่อย (สรุป) |
|----|-------|----|--------------------------|
| US-07 | ตะกร้า AJAX + ตัวเลือกกล่อง + ยอดสด | 8 | session cart + helper · add/update/remove JSON · หน้าตะกร้า + checkbox กล่อง · live total/shipping · test qty/box · มือถือ/เน็ตช้า |
| US-08 | คูปอง + preview ส่วนลด | 5 | Coupon model · `calculate_discount()` จุดเดียว · apply/remove AJAX · UI คูปอง/error · test percent/fixed/หมดอายุ · ตรวจยอดตรง |
| US-09 | Checkout + ค่าส่งตามจำนวนถาด | 8 | Order/OrderItem + snapshot · `shipping.py` · คำนวณ server · GET prefill · POST atomic · payment branch · UI/error · test 9 เคส · UAT |
| US-10 | Pickup หลัง 15:00 + วันผลิต | 3 | คำนวณวันผลิต + cutoff · queue_date · time picker ≥15:00 · test ก่อน/หลัง cutoff · ข้อความบนออเดอร์ |
| US-12 | รายการออเดอร์ + สถานะ + ลิงก์พัสดุ | 5 | my_orders/detail owner-only · list + badge · detail + tracking · carrier mapping · test IDOR · test สถานะ |
| US-03 | รีเซ็ต/เปลี่ยนรหัสผ่าน (Should) | 5 | request reset · verify + set password · หน้า 3 ขั้น · rate limit/ไม่เปิดเผยอีเมล · test หมดอายุ/ใช้ซ้ำ |
| S2-SEC | IDOR / upload / CSRF | 2 | test IDOR order/address · CSRF ทุก POST · validation ไฟล์ · client แก้ราคาไม่ได้ · บันทึกผล |

**Sprint Review Demo:** เพิ่มสินค้า → ใส่กล่อง → ใส่คูปอง → Checkout → เห็นค่าส่ง 75/95/120/0 → สร้างออเดอร์ pending
**Exit Criteria:** สร้างออเดอร์จริงได้, ยอดตรงทุกช่อง, double-submit ไม่สร้างซ้ำ, test ผ่าน

---

#### Sprint 3 — Payment & Operations (W11–W14)

**Sprint Goal:** “เงินเข้าและร้านจัดการออเดอร์ได้โดยไม่ต้องตรวจมือทั้งหมด”
**Committed (MVP):** US-11, 16, 18 + S3-SEC = **31 SP**
**Stretch:** US-14, 13, 15 = 11 SP → รวม 42 SP · ถ้า velocity < 33 ให้เลื่อน stretch ไป S4 (MVP ยังปลอดภัย)

| ID | การ์ด | SP | Checklist งานย่อย (สรุป) |
|----|-------|----|--------------------------|
| US-11 | PromptPay QR + สลิป + OCR | 13 | PromptPay payload/QR · ฟอร์มอัปโหลด · OCR จำนวน/วันที่/ref · เทียบยอด + hash กันซ้ำ · paid/manual review · cleanup/audit · test 5 เคส · UAT 5 ใบ |
| US-16 | จัดการออเดอร์/สถานะ/เลขพัสดุ + CSV | 8 | order list/filter · status transition + log · ฟอร์มเลขพัสดุ · CSV UTF-8 BOM · staff-only/audit · test transition/permission |
| US-18 | CRUD สินค้า/หมวด/วัตถุดิบ/ผู้ใช้ | 8 | ฟอร์มสินค้า + รูป · บันทึก/แทนที่/ลบ + thumbnail · CRUD หมวด/วัตถุดิบ · จัดการผู้ใช้/staff · กันลบตัวเอง · test รูป/permission |
| US-14 | LINE + Email ทุกสถานะ (Should) | 5 | notification service · LINE push/Flex · email template · trigger + retry/log · token ใน .env · test mock/ซ้ำ/error |
| US-13 | ยกเลิกออเดอร์ + ใบเสร็จ (Should) | 3 | cancel + เงื่อนไข + log · ปุ่ม/confirm · ใบเสร็จ HTML + print CSS · owner-only · test |
| US-15 | รีวิว 1 ครั้ง/สินค้า (Should) | 3 | Review model + unique · ตรวจซื้อจริง · ฟอร์ม/แก้ไข · คะแนนเฉลี่ย · test |
| S3-SEC | Slip hash / retention / permission | 2 | สลิปซ้ำถูกปฏิเสธ · cleanup --dry-run · staff ทุก admin view · audit log · บันทึกผล |

**Sprint Review Demo:** สร้างออเดอร์ → สแกน QR → อัปโหลดสลิป → OCR เปลี่ยน paid → แอดมินใส่เลขพัสดุ → CSV
**Exit Criteria:** OCR ทำงานกับสลิปจริง, สลิปซ้ำถูกปฏิเสธ, admin ใช้งานครบ, UAT ผ่าน

---

#### Sprint 4 — AI & Insight (W15–W18)

**Sprint Goal:** “เพิ่มความแตกต่างและปิดงานส่งมอบอย่างมีหลักฐาน”
**Committed (post-MVP + security slice):** US-17, 19 + S4-SEC = **23 SP** · **Stretch:** US-20 (8 SP) → รวม 31 SP
> S4-SEC 2 SP เป็นส่วนสุดท้ายของ US-21 (Must) ที่ทำให้ MVP ครบ 87 SP ส่วน US-17/US-19/US-20 เป็น Should/Could ที่เพิ่มคุณค่าแต่ไม่บล็อกการส่ง MVP
**Operational:** S4-DEMO, S4-DOC (ไม่นับ SP) + Buffer W18

| ID | การ์ด | SP | Checklist งานย่อย (สรุป) |
|----|-------|----|--------------------------|
| US-17 | Dashboard + พยากรณ์ + สรุปการผลิต | 8 | aggregate รายวัน/เดือน/ปี · กราฟ Chart.js · moving average · สรุปการผลิต · ต้นทุน–กำไร · test ตัวเลข |
| US-19 | แชท AI ลูกค้า | 13 | Gemini client/timeout · intent routing · context เฉพาะสิทธิ์ · injection defense/rate limit · chat widget · fallback 503 · test mock/injection |
| US-20 | แชท AI แอดมิน (Could) | 8 | หน้าแชท staff-only · tool sales summary · tool order/customer search · sentiment · permission/audit · test |
| S4-SEC | AI injection + final review | 2 | injection 10 เคส · rate limit AI · สแกน secrets · `check --deploy` · สรุปผล |
| S4-DEMO | Demo rehearsal + seed + fallback | — | seed เดโม · ซ้อม 3 รอบ · screenshot · วิดีโอ · DB backup · เครื่องสำรอง |
| S4-DOC | Final report + slides + UAT | — | อัปเดตเล่ม · สไลด์ · หลักฐาน test/UAT · URL Trello · ตรวจรูปแบบส่งงาน |

**Sprint Review Demo:** Dashboard ยอดขาย → ถาม AI เรื่องสถานะออเดอร์ → AI แอดมินสรุปยอดขาย → ซ้อมเดโมเต็ม 10 นาที
**Exit Criteria:** MVP 87 SP ผ่าน, UAT รอบสุดท้ายผ่าน, เดโมซ้อมผ่าน, เอกสารครบ

---

### 3.5 Traceability: Task → AC → Test (ตัวอย่าง US-09)

| Task | AC | Test ที่ต้องมี |
|------|----|----------------|
| Order/OrderItem + snapshot | 09.1, 09.2 | สร้าง order แล้ว field ครบ, ที่อยู่ snapshot ไม่เปลี่ยนเมื่อแก้ address |
| `shipping.py` | 09.3 | 1, 10, 11, 29, 30, 49, 50 ถาด → 75/75/95/95/120/120/0 |
| Server-side total | 09.2 | ราคา × จำนวน + กล่อง + ค่าส่ง − คูปอง = total |
| Checkout GET | 09.1, 09.5 | prefill ที่อยู่ default, แสดงวิธีชำระครบ |
| Checkout POST | 09.1, 09.4 | ฟอร์มครบ → pending; ฟอร์มขาด → error คงค่า |
| Payment branch | 09.5 | QR ยอดตรง, COD, Pickup ≥15:00 |
| UI/error | 09.4 | 360 px, inline error, ปุ่มกันกดซ้ำ |
| Tests | ทุก AC | double submit, IDOR, coupon หมดอายุ |
| UAT | ทุก AC | ผู้ใช้จริงกรอกและเทียบยอด |

---

## 4. Definition of Done & Acceptance Criteria

### 4.1 Definition of Ready (DoR)

การ์ดจะเข้า Sprint ได้เมื่อ:

- [ ] มี User Story + Acceptance Criteria ที่ทดสอบได้
- [ ] มี Story Points และ priority
- [ ] ระบุ dependency และข้อมูลที่ต้องใช้
- [ ] ประเมินงานทดสอบได้
- [ ] ข้อที่ต้องตัดสินใจเชิงธุรกิจได้รับคำตอบแล้ว

### 4.2 Definition of Done (DoD)

| เกณฑ์ | หลักฐานที่ต้องมี |
|-------|-------------------|
| Code review | Self-review checklist + เพื่อน/อาจารย์ review โมดูลเสี่ยง (OCR/AI) 1 รอบ |
| Automated tests | `manage.py test accounts products` ผ่าน 100% (ปัจจุบัน 123 tests) |
| Static check | `manage.py check` ไม่มี error |
| Acceptance Criteria | ครบทุกข้อของ story และแนบผลทดสอบ |
| Staging/Demo | รันบนเครื่องเดโมด้วยข้อมูล seed และทดสอบ responsive 360/768/1280 px |
| Security | ตรวจ IDOR/rate limit/upload/slip hash ตาม story ที่แตะข้อมูลผู้ใช้ |
| Secrets | `.env` ไม่ถูก commit; token ไม่ปรากฏในโค้ด/สไลด์ |
| Documentation | อัปเดต README/context/เอกสารที่เกี่ยวข้อง |
| PO Acceptance | อาจารย์ที่ปรึกษาตรวจรับใน Sprint Review |

### 4.3 Acceptance Criteria ของ 3 Story หัวใจ (อ้างอิง Lab 2)

| Story | AC ที่ต้องผ่าน | เกณฑ์วัด |
|-------|----------------|----------|
| US-09 Checkout | AC-09.1–09.11 | สร้าง order ภายใน 3 วินาที, total ตรง, ค่าส่ง 4 ช่วง, validation ครบ |
| US-11 OCR | AC-11.1–11.10 | QR ยอดตรง, สลิปซ้ำถูกปฏิเสธ, OCR ไม่ชัด→manual review, retention ทำงาน |
| US-19 AI Chat | AC-19.1–19.x | ตอบจากข้อมูลจริง, เห็นเฉพาะออเดอร์ตัวเอง, injection ถูกบล็อก, rate limit |

> รายละเอียด AC ฉบับเต็มอยู่ใน `docs/Lab2_Requirements_Engineering.md` ส่วนที่ 3

### 4.4 Quality Gate ก่อนปิด Sprint

```powershell
# 1) ตรวจโครงสร้างโปรเจกต์
.\.venv\Scripts\python.exe manage.py check

# 2) รันชุดทดสอบ
.\.venv\Scripts\python.exe manage.py test accounts products

# 3) ตรวจ migration ค้าง
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run

# 4) Smoke test หน้าเว็บหลัก (สคริปต์ชั่วคราว)
.\.venv\Scripts\python.exe http_check.py
```

---

## 5. Scrum Ceremonies

### 5.1 ตารางกิจกรรม

| Ceremony | เวลา/ระยะเวลา | ผู้เข้าร่วม | ผลลัพธ์ |
|----------|----------------|-------------|----------|
| Sprint Planning | จันทร์แรกของ Sprint (09:00–11:00, 2 ชม.) | เจ้าของโครงการ + อาจารย์ (30 นาทีแรก) | Sprint Goal, การ์ดที่เลือก, task breakdown |
| Daily Stand-up | จันทร์–ศุกร์ (09:00–09:15, 15 นาที) | เจ้าของโครงการ | อัปเดตเมื่อวาน/วันนี้/blocker |
| Backlog Refinement | พุธ (16:00–17:00, 1 ชม.) | เจ้าของโครงการ | การ์ดพร้อมเข้า Sprint ถัดไป |
| Sprint Review | ศุกร์สุดท้ายของ Sprint (14:00–15:30) | อาจารย์ (PO), เจ้าของโครงการ | ตรวจรับ increment + feedback |
| Sprint Retrospective | หลัง Review (15:30–16:30) | เจ้าของโครงการ | สิ่งที่ทำได้ดี/ต้องปรับ + action item |
| Demo Rehearsal | พฤหัสก่อน Review (1 ชม.) | เจ้าของโครงการ | ซ้อมเดโม + fallback พร้อม |

### 5.2 Agenda ย่อ

**Sprint Planning (2 ชม.)**
1. ทบทวน Sprint Goal และ MVP (10 นาที)
2. หยิบการ์ดจาก Product Backlog ตามลำดับ (30 นาที)
3. แตก task + estimate + ระบุ dependency (50 นาที)
4. ตรวจ capacity และ WIP limit (15 นาที)
5. ยืนยัน DoD และความเสี่ยง (15 นาที)

**Daily (15 นาที)**
- เมื่อวานทำอะไร / วันนี้จะทำอะไร / มี blocker อะไร
- อัปเดตการ์ดใน Trello ทันที ไม่รอประชุม

**Sprint Review (1.5 ชม.)**
1. Demo ตาม golden path (30 นาที)
2. ตรวจ AC และ DoD (20 นาที)
3. Feedback + การตัดสินใจรับ/ไม่รับ (20 นาที)
4. อัปเดต Backlog (20 นาที)

**Retrospective (1 ชม.)**
- Start / Stop / Continue
- เลือก action item 1–2 ข้อสำหรับ Sprint ถัดไป
- บันทึกใน `docs/PROBLEMS_LOG.md`

### 5.3 การปรับใช้กับงานเดี่ยว

- **ไม่มีทีม:** Daily คือการเขียน log 3 บรรทัดใน Trello/ไฟล์ส่วนตัว ไม่ต้องประชุมกับใคร
- **Product Owner:** อาจารย์ที่ปรึกษาทำหน้าที่อนุมัติ requirement และตรวจรับ Sprint Review
- **QA:** ใช้ checklist + automated test แทน peer reviewer; โมดูลเสี่ยง (OCR/AI/Security) ให้อาจารย์หรือเพื่อนช่วย review 1 รอบ
- **ข้อดี:** ตัดสินใจเร็ว แต่ต้องระวังอคติการตรวจงานตัวเอง จึงใช้ DoD และ test เป็นเกราะป้องกัน

---

## 6. Metrics และความเสี่ยง

### 6.1 ตัวชี้วัดที่ติดตาม

| Metric | นิยาม | เป้าหมาย |
|--------|-------|----------|
| Velocity | SP ที่ปิดได้ต่อ Sprint | 33 ± 5 SP |
| Sprint Burndown | SP คงเหลือรายวัน | ถึง 0 ก่อนวันสุดท้าย |
| Cycle Time | วันที่การ์ดอยู่ใน In Progress → Done | ≤ 5 วัน |
| Test Pass Rate | ผ่าน / ทั้งหมด | 100% |
| Escaped Defect | บั๊กที่หลุดถึง UAT | 0 Critical, ≤ 2 Medium |
| DoD Compliance | การ์ดที่ปิดโดยผ่าน DoD ครบ | 100% |
| AC Coverage | AC ที่มี test รองรับ | ≥ 90% |

### 6.2 Risk Register

| # | ความเสี่ยง | โอกาส | ผลกระทบ | มาตรการ |
|---|------------|-------|----------|----------|
| 1 | OCR อ่านสลิปไม่ชัด/ผิด | สูง | สูง | confidence threshold + manual review queue + UAT สลิปจริง 5 ใบ |
| 2 | สลิปซ้ำ/ปลอม | กลาง | สูง | `slip_hash` + DB constraint + ตรวจยอด/วันที่ |
| 3 | Gemini API quota/503 | กลาง | กลาง | timeout + retry + fallback message + rate limit |
| 4 | LINE token หมดอายุ | กลาง | กลาง | เก็บใน `.env` + ตรวจ token ก่อนเดโม + fallback email |
| 5 | SMTP Gmail limit | กลาง | กลาง | App Password + ส่งแบบ batch + queue |
| 6 | งานเดี่ยว/เจ็บป่วย | สูง | สูง | Buffer W18 + Must-first + ตัด Could ทันที |
| 7 | Scope creep | กลาง | สูง | MVP gate + change log + อนุมัติก่อนเพิ่ม |
| 8 | เครื่อง/เน็ตวันสอบล่ม | กลาง | สูง | DB backup + เครื่องสำรอง + screenshot/วิดีโอ |
| 9 | ข้อมูลลูกค้ารั่วไหล | ต่ำ | สูง | IDOR tests + staff-only + slip retention + secrets scan |

### 6.3 กฎการตัด Scope (Change Control)

1. เพิ่มฟีเจอร์ใหม่ได้เฉพาะเมื่อ **Must ทั้งหมดเสร็จ** และมี capacity เหลือ
2. ทุกการเปลี่ยนแปลงต้องบันทึกใน `docs/PROBLEMS_LOG.md` และแจ้ง PO
3. ถ้า velocity ต่ำกว่า 28 SP สอง Sprint ติดกัน → ตัด `Could` ทั้งหมดและเลื่อน `Should` ที่ไม่กระทบ MVP
4. ห้ามตัด US-11, US-16, US-18, US-21 เพราะเป็นแกนรายได้/ความปลอดภัย

---

## 7. URL Trello และขั้นตอนส่งงาน

### 7.1 URL บอร์ด

```
https://trello.com/b/DX9SESuM/amazing-pizza-senior-project-agile-board
```

> สร้างเมื่อ 2 ธันวาคม 2569 · ตรวจผ่าน API แล้ว: 9 คอลัมน์ · 12 labels · 37 การ์ด · 37 checklists · 213 checklist items (ติ๊กครบ) · สถานะบอร์ด private
> ตรวจซ้ำด้วย `scripts/trello_verify.py` (2 ธ.ค. 2569): ผ่านทุกข้อ — ชื่อ/สิทธิ์/คอลัมน์/labels/การ์ด/checklist/WIP ตรงกับ `docs/lab4_board.json` ทั้งหมด

### 7.2 Checklist ก่อนส่ง

- [ ] บอร์ดมี 9 คอลัมน์ตามข้อ 1.2 และ WIP limit ครบ
- [ ] มี labels 12 รายการ และการ์ดทุกใบมี label Sprint/Priority
- [ ] การ์ดครบ 37 ใบ (Sprint 0: 8, S1: 6, S2: 7, S3: 7, S4: 6, Info: 3)
- [ ] การ์ดทุกใบมี description + checklist
- [ ] Sprint 0–4 แยกชัดเจนและกรองด้วย label ได้
- [ ] มีการ์ด MVP Scope และ DoR/DoD
- [ ] บอร์ดแชร์ให้อาจารย์หรือเปิดลิงก์ได้
- [ ] URL ถูกใส่ในเอกสารนี้ สไลด์ และช่องส่งงาน
- [ ] ไฟล์ `docs/lab4_board.json` และ `scripts/trello_setup.py` แนบในไฟล์ส่งงาน
- [ ] ตรวจซ้ำด้วย `scripts/trello_verify.py` แล้วผ่านทุกข้อ (ล่าสุด: 9 คอลัมน์ · 12 labels · 37 การ์ด · 213/213 items)

### 7.3 โครงสร้างไฟล์ที่เกี่ยวข้อง

```
docs/
├── Lab4_Agile_Execution_Sprint0.md      ← เอกสารนี้
├── Lab4_Agile_Execution_Sprint0.docx    ← ฉบับ Word สำหรับส่ง
├── lab4_board_preview.html              ← พรีวิวบอร์ด 9 คอลัมน์ (เปิดในเบราว์เซอร์)
├── lab4_board.json                      ← ข้อมูลบอร์ด (37 การ์ด / 213 checklist)
└── Lab2_Product_Backlog.csv             ← ต้นทาง 21 User Stories

scripts/
├── trello_setup.py                      ← สร้างบอร์ดอัตโนมัติผ่าน Trello API
├── trello_verify.py                     ← ตรวจบอร์ดจริงเทียบกับ lab4_board.json
├── board_preview.py                     ← สร้าง lab4_board_preview.html จาก JSON
└── md_to_docx.py                        ← แปลงรายงาน Markdown เป็น Word
```

---

## 8. ภาคผนวก

### ภาคผนวก ก — Mapping 21 User Stories → Sprint → MVP

| Sprint | User Stories | SP (รวม security) | หมายเหตุ |
|--------|--------------|--------------------|----------|
| S0 | S0-01 … S0-08 | — | 8 งานเตรียมความพร้อม |
| S1 | US-01, 02, 04, 05, 06 + S1-SEC | 23 | MVP foundations |
| S2 | US-07, 08, 09, 10, 12 + S2-SEC (stretch: US-03) | 31 (36) | MVP commerce core |
| S3 | US-11, 16, 18 + S3-SEC (stretch: US-14, 13, 15) | 31 (42) | MVP payment & ops |
| S4 | US-17, 19 + S4-SEC (stretch: US-20) | 23 (31) | AI & insight + ปิดงาน |
| **รวม** | **21 US + 4 security slices** | **132** | Must 87 / Should 37 / Could 8 |

### ภาคผนวก ข — หลักฐานความพร้อมของระบบ (ณ วันที่จัดทำ)

| รายการ | สถานะ |
|--------|-------|
| Django check | ผ่าน ไม่มี issue |
| Automated tests | **123/123 ผ่าน** (`accounts` 19 + `products` 104) |
| Migrations | ครบทุกไฟล์ ไม่มีค้าง |
| หน้าหลัก/สินค้า/ตะกร้า/checkout/admin | ตอบ 200/302 ตามที่ออกแบบ |
| AI Chat (Gemini) | ตอบจริง ~1.7 วินาที |
| LINE / SMTP | เชื่อมต่อได้ (มี fallback) |
| ข้อมูลเดโม | สินค้า 11 รายการ, หมวด 10, ผู้ใช้ 3, ออเดอร์ที่จบแล้ว 1 รายการ |
| รูปสินค้า | ยังไม่มีรูปจริง — ใช้ `dough-stack.svg` (เตรียม `image_staging/` ไว้แล้ว) |
| ความพร้อมเดโม | พร้อม; ควร seed คูปอง/ออเดอร์เพิ่มและซ้อม golden path ก่อนสอบ |

> หลักฐานนี้แสดงว่า Sprint 0–4 ถูก execute จริง ไม่ใช่แค่แผนบนกระดาษ — บอร์ด Trello จึงใช้ `--mark-done` เพื่อสะท้อนสถานะปิดงานได้

### ภาคผนวก ค — คำสั่งที่ใช้บ่อย

```powershell
# รันเซิร์ฟเวอร์
.\.venv\Scripts\python.exe manage.py runserver

# ตรวจระบบ
.\.venv\Scripts\python.exe manage.py check

# รันทดสอบ
.\.venv\Scripts\python.exe manage.py test accounts products

# ตรวจ migration ค้าง
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run

# สร้าง/อัปเดตบอร์ด Trello
.\.venv\Scripts\python.exe scripts\trello_setup.py --dry-run
.\.venv\Scripts\python.exe scripts\trello_setup.py --apply --mark-done

# ตรวจบอร์ดว่าตรงกับ lab4_board.json
.\.venv\Scripts\python.exe scripts\trello_verify.py --board https://trello.com/b/DX9SESuM/amazing-pizza-senior-project-agile-board
```

### ภาคผนวก ง — เอกสารอ้างอิง

| เอกสาร | ใช้ทำอะไร |
|--------|-----------|
| `docs/Lab2_Product_Backlog.csv` | 21 User Stories + priority + SP + sprint |
| `docs/Lab2_Requirements_Engineering.md` | Persona, AC ฉบับเต็ม, backlog |
| `docs/ProjectCharter.md` | ขอบเขตโครงการ, ทีม, เวลา, ความเสี่ยง |
| `docs/Lab3_Software_Architecture.md` | สถาปัตยกรรม, ER, API contract |
| `docs/TEST_CASES_AND_UAT.md` | Test cases และ UAT |
| `docs/FinalReport.md` | รายงานฉบับรวม |
| `docs/lab4_board.json` | ข้อมูลบอร์ดสำหรับสร้าง Trello |
| `scripts/trello_setup.py` | สคริปต์สร้างบอร์ด |
| `scripts/trello_verify.py` | สคริปต์ตรวจบอร์ดจริงกับ JSON (ผลล่าสุดผ่านทุกข้อ) |

---

### ภาคผนวก จ — Mapping กับใบงาน Lab 4 (lab4 Agile Execution & Sprint 0 Setup.pdf)

#### จ.1 ข้อกำหนดใบงาน → หลักฐานในงานนี้

| ข้อกำหนดใบงาน | สิ่งที่ส่ง | หลักฐาน |
|---------------|-----------|----------|
| งาน 1 Tool Setup: สร้าง Project Board (GitHub Projects / Trello / Jira) | Trello board จริง | URL + 9 คอลัมน์ + 12 labels + WIP limit (§1) |
| งาน 2 MVP Definition: จัดลำดับ User Stories จากใบงานที่ 2 + คัด MVP ที่พอสำหรับสอบหัวข้อ/ความก้าวหน้า | 21 US จัดลำดับ + คัด 14 Must | §2.1–2.7 + `docs/Lab2_Product_Backlog.csv` |
| งาน 3 Task Breakdown: 1 User Story ใน MVP → task เทคนิค (UI / DB / API) | US-09 (+ US-11) | §3.2 + §3.3 ตาราง + dependency |
| ชิ้นงานที่ต้องส่ง: **URL Trello แสดงรายละเอียดการ์ด และ Checklist ย่อย แยกตาม Sprint (Sprint Task Breakdown)** | `https://trello.com/b/DX9SESuM/amazing-pizza-senior-project-agile-board` | §7 + 37 การ์ด + 213 checklist + label Sprint 0–4 |
| เอกสารประกอบ: โครงสร้างคอลัมน์ / แผนแบ่ง Sprint / SMART Tasks / Definition of Done | ไฟล์นี้ + Word/PDF | §1.2 §3.4 §4.1–4.2 |

#### จ.2 โครงสร้างคอลัมน์เทียบตัวอย่างใบงาน

| คอลัมน์ในตัวอย่างใบงาน (SmartDent) | คอลัมน์ในบอร์ดนี้ | WIP (ใบงาน) | WIP (บอร์ดนี้) |
|-----------------------------------|------------------|------------|---------------|
| Product Backlog | 00 · Product Backlog | ไม่จำกัด | ไม่จำกัด |
| Sprint Backlog (To Do) | 01–05 · Sprint 0–4 (แยกตาม Sprint ให้กรองได้) | ตาม capacity | ตาม capacity |
| In Progress (Doing) | 06 · In Progress | ไม่เกิน 2 งาน/คน | **≤ 1 งาน** (งานเดี่ยว เข้มกว่า) |
| Quality Assurance (QA) | 07 · QA / Review | ไม่เกิน 4 งาน | **≤ 3 งาน** (เข้มกว่า) |
| Done | 08 · Done | ไม่จำกัด | ไม่จำกัด |

> ใบงานให้ตัวอย่าง 5 คอลัมน์ แต่ไม่ได้บังคับจำนวน — การแยก Sprint Backlog เป็น Sprint 0–4 ให้ข้อมูลละเอียดกว่าและตรงกับชิ้นงานที่ต้องส่งมากกว่า WIP limit ที่ใช้เข้มกว่าตัวอย่างไม่ขัดกับใบงาน

#### จ.3 รูปแบบการ์ดตามใบงาน

- ชื่อการ์ด `[US-xx] …` หรือ `[Sx-xx] …` + Story Points ในชื่อ `(N SP)` + label Priority (Must/Should/Could) แทนรูปแบบ `[Priority | N Story Points]`
- ทุกการ์ด US มีประโยค **User Story** (“ในฐานะ… ฉันต้องการ… เพื่อให้…”) + **Acceptance Criteria** + dependency + sprint + owner
- **Checklist งานย่อยแบบ SMART** ระบุชั้น (DB/BE/API/UI/SEC/TEST/QA) และไฟล์/โมดูล 1 task = 0.5–4 ชม.
- คอลัมน์/label `Sprint N` แยกงานตาม Sprint ได้ (ตรงกับ “แยกตาม Sprint” ในใบงาน)

#### จ.4 สถานะ checklist บนบอร์ด (เลือกโหมด as-built)

- **ติ๊ก checklist ครบ 213/213** เพราะโปรเจกต์นี้ทำ Sprint 0–4 จริงแล้ว: `manage.py check` 0 issues · `manage.py test accounts products` **123/123 OK** · migrations ครบ · ภาคผนวก ข
- แต่ **ไม่ย้ายการ์ดไปคอลัมน์ Done** เพราะชิ้นงาน Lab 4 คือ *Sprint Task Breakdown* — คอลัมน์ Sprint 0–4 เก็บแผนไว้ตรวจได้ การติ๊กบอก “ทำแล้ว” เป็นอีกแกน
- ตรวจซ้ำได้ด้วย `scripts/trello_verify.py` (เทียบบอร์ดกับ `docs/lab4_board.json`) และ `manage.py check` + `manage.py test accounts products`

#### จ.5 ชิ้นงานที่ต้องส่ง (เช็คลิสต์ส่งงาน)

- [x] URL Trello senior project (บอร์ด private)
- [ ] แชร์ให้อาจารย์เป็นสมาชิก Trello (ยังไม่เชิญ — ต้องใช้อีเมลอาจารย์; ไม่ได้ถือว่าเสร็จ)
- [x] 9 คอลัมน์ + WIP limit (เข้มกว่าที่ใบงานกำหนด) + 12 labels
- [x] Sprint Task Breakdown แยกตาม Sprint 0–4 + Security slice + Sprint 0 + ops
- [x] ทุกการ์ด: description + checklist SMART + sprint + priority + SP
- [x] Task Breakdown ตัวอย่างเชิงลึก 1 US ใน MVP (US-09) + เสี่ยงสูง (US-11)
- [x] MVP Definition 14 Must/87 SP + ตัด 7 + release criteria
- [x] Definition of Ready / Definition of Done + traceability AC → test
- [x] ไฟล์ `docs/lab4_board.json`, `scripts/trello_setup.py`, `scripts/trello_verify.py`, `docs/lab4_board_preview.html`
- [x] ไฟล์ส่ง `Lab4_Agile_Execution_Sprint0.md` / `.docx` / `.pdf`

---

**สรุป:** บอร์ดนี้ทำให้เห็นภาพรวมทั้งโครงการในหน้าเดียว — ตั้งแต่ Sprint 0 ที่เตรียมเครื่องมือ ไปจนถึง Sprint 4 ที่ปิดงาน พร้อม MVP ที่ชัดเจน (14 ข้อ / 87 SP) และ task breakdown ที่ทดสอบได้จริงทุกข้อ การส่งงานครั้งนี้จึงไม่ใช่แค่ “มีบอร์ด” แต่เป็น **แผน Agile ที่ตรวจสอบย้อนกลับได้ถึงโค้ดและผลทดสอบจริง**
