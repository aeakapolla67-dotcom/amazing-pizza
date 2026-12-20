# ปิดและเปิดเซิฟ Docker (Amazing Pizza)

ทุกคำสั่งรันในโฟลเดอร์โปรเจกต์ `D:\projectend3`. Stack ชื่อ `amazing-pizza`
service: `db` (PostgreSQL 18) + `web` (Django + gunicorn, port **8000**).
เว็บที่ **http://localhost:8000** (admin `/admin/`, แดชบอร์ด `/admin-dashboard/`).

## ปิดเซิฟ (Stop)

```powershell
docker compose stop                 # หยุด container แต่เก็บไว้ (เปิดใหม่เร็ว)
docker compose down                 # หยุด + ลบ container + network (เก็บ volumes/ข้อมูล)
```

- ปิดแบบง่ายถ้ารัน foreground: `Ctrl+C`. เรารันแบบ `-d` อยู่ → ใช้ `stop`/`down`.
- ⚠️ **อย่าใช้ `docker compose down -v`** → ลบ volumes `pgdata`, `media`, `staticfiles`, `image_staging`, `logs`, `easyocr`, `torch`
  **ข้อมูล DB + บัญชี + ไฟล์สลิปหายหมด** (backup `pg_dump` + `media` ก่อน).

## เปิดเซิฟ (Start)

```powershell
docker compose up -d                # เปิด (ใช้ image เดิม; entrypoint รัน migrate + collectstatic อัตโนมัติ)
docker compose start                # ถ้าเคย `stop` ไว้
```

- แก้ **โค้ด / Python / templates / CSS** → `docker compose up -d --build`
  (โค้ดถูก `COPY` ตอน **build**; `docker compose restart` ไม่พอ. CSS ใหม่ + `collectstatic` ผ่าน entrypoint.)
- แก้แค่ **`.env`** → `docker compose up -d` (recreate ด้วย env ใหม่, ไม่ต้อง `--build`.)
- restart เฉพาะ web: `docker compose restart web`.
- ครั้งแรกสุด: เตรียม `.env`, `docker compose up -d --build`,
  `docker compose exec web python manage.py createsuperuser`,
  `docker compose exec web python manage.py seed_assumed_costs`. (ดู `docs/DOCKER.md`.)

## เช็คสถานะ / log

```powershell
docker compose ps                   # ดู container + healthy
docker compose logs -f web          # log เรียลไทม์ (Ctrl+C ออก)
docker compose exec web python manage.py check
```

## เปิดเว็บสาธารณะชั่วคราว (Cloudflare Quick Tunnel)

```powershell
powershell -ExecutionPolicy Bypass -File scripts\publish-public.ps1
```

- สคริปต์จะเปิด Docker stack ให้เอง แล้วพิมพ์ลิงก์ `https://<random>.trycloudflare.com`
- ต้องเปิดเครื่อง + Docker Desktop + cloudflared ค้างไว้ตลอดที่ต้องการให้เว็บออนไลน์
- หยุด tunnel: `Stop-Process -Id <PID>` (สคริปต์แสดง PID ให้) — ดับเบิลคลิกปิดเครื่องก็หลุดเช่นกัน
- โดเมนจริง `amezing.com`: ต้องเปลี่ยน nameservers ที่ GoDaddy เป็น Cloudflare ก่อน แล้วรัน `scripts\publish-public.ps1 -Mode named`

ข้อมูล (DB/บัญชี/media) อยู่ใน **volumes เก็บไว้** — ปิด-เปิดแล้วไม่หาย
(ไม่ใช้ `down -v`). อย่าใช้ `docker compose down -v`, `docker stop/rm` มั่ว
(มี container โปรเจกต์อื่น paused อยู่บนเครื่อง; ดู `docs/DOCKER.md`).
