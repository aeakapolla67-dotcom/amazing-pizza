# Docker — Amazing Pizza (Django 5.2 + PostgreSQL 18 + easyocr/OpenCV)

เสริมของเดิม **ไม่ได้บังคับ** และ **ไม่แตะโค้ดแอป/`.env`/DB**. ยังใช้ local `.venv` ได้เหมือนเดิม (`docs/DEPLOYMENT_AND_DEMO.md`).

## ไฟล์
| ไฟล์ | ใช้ |
|---|---|
| `Dockerfile` | Python 3.11 slim + libpq/Pillow/OpenCV/easyocr runtime + `requirements.txt` + `gunicorn`, non-root, `ENTRYPOINT sh docker/entrypoint.sh`, `CMD gunicorn config.wsgi:application :8000`, `EASYOCR_MODULE_PATH/TORCH_HOME` |
| `docker/entrypoint.sh` | รอ DB → `migrate --noinput` → `collectstatic --noinput` → `SEED_PRODUCTS=1` (optional) → `exec "$@"` |
| `docker-compose.yml` | `db: postgres:18-alpine` + `web`, env_file `.env`, `DB_HOST=db`, `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, volumes `pgdata/media/staticfiles/image_staging/logs/easyocr/torch`, healthcheck, `depends_on`, `${WEB_PORT:-8000}:8000` |
| `docker-compose.db.yml` | **DB-only** PostgreSQL 18 + port `${DB_PORT_EXPOSED:-5432}:5432`; app รัน `.venv` ตัวเอง `DB_HOST=localhost` |
| `.dockerignore` | `.venv`, `__pycache__`, `.git`, **`.env`/`.env.*` (ไม่ bake secret)**, `staticfiles/media/...`, caches, docs, tests, artifacts |

## ใช้งาน
```powershell
# 1) ก่อนอื่น
#    - ตั้ง .env (ห้าม commit!): DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT, DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS,
#      DJANGO_DEBUG=False, + Gemini/LINE/SMTP ตาม .env.example
#    - หนีการ interpolation ของ Compose: ถ้าค่าใน .env มี `$` ใช้ `$$` (เช่น DJANGO_SECRET_KEY=...<prefix>$$<suffix>)
#    - backup ก่อน: pg_dump ... (PG18) + copy media/ ; แนะนำ `git init` + commit ก่อน (ตอนนี้โปรเจกต์ยังไม่ใช่ git repo)

# 2A) เต็มระบบ (db + web)
docker compose up -d --build
docker compose logs -f web
docker compose down                 # เก็บ volume
# docker compose down -v            # ⚠️ ลบ pgdata+media ด้วย (ย้อนไม่ได้; backup ก่อน)

# 2B) DB-only (เสี่ยงต่ำสุด ใช้ venv เดิม)
docker compose -f docker-compose.db.yml up -d
# app:
#   DB_HOST=localhost DB_PORT=5432 DB_NAME=pizza_db DB_USER=pizza_user DB_PASSWORD=... `
#   .\.venv\Scripts\python.exe manage.py migrate
#   .\.venv\Scripts\python.exe manage.py runserver

# ตรวจ compose ไม่ต้องสร้าง
docker compose config --quiet

# seed สินค้า (optional)
docker compose exec web python seed_products.py
# หรือ restart พร้อม SEED_PRODUCTS=1

# production check + test
docker compose exec web python manage.py check
docker compose exec web python manage.py test accounts products --noinput
```

## production
- `DJANGO_DEBUG=False`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SECRET_KEY`, `CSRF_TRUSTED_ORIGINS` (ถ้าจำเป็น), `DB_*`, `Gemini/LINE/SMTP`
- reverse proxy (nginx/caddy) + TLS; `gunicorn`; static `/app/staticfiles`, media `/app/media` (volume); `collectstatic`
- **backup `pgdata` + `media` + slips + `.env`(ไม่ใช่ใน image)** + ซ้อม restore + `pg_dump`; **`manage.py check --deploy`**; `makemigrations --check`
- **อย่า `docker compose down -v`** โดยไม่ backup

## ข้อจำกัด/สิ่งต้องรู้ (ตามความจริง)
- **`docker build -t amazing-pizza .` สำเร็จ** (image `amazing-pizza`; ติดตั้ง Django 5.2.20 + torch 2.15 + easyocr + CUDA `nvidia-*` + gunicorn; image ใหญ่มาก) + `docker compose config --quiet` **ผ่าน** 2 ไฟล์; **แต่ยังไม่ได้ `docker compose up` + `manage.py test` ใน container เต็ม** (port `.env` `$<suffix>` + 8000 ชนเครื่อง + เวอร์ชันใน image ต่างจาก local venv)
- **PostgreSQL เครื่องนี้ = 18.4** → `postgres:18-alpine`; ปรับถ้าใช้ version อื่น
- **easyocr ดาวน์โหลดโมเดลครั้งแรก** (เชื่อมเน็ต) → volume `easyocr`/`torch`; offline ต้อง pre-seed cache
- **secrets**: `.env` ไม่ bake เข้า image; `.dockerignore`; **`.env` ยังใช้ python-dotenv ในแอป** + Compose `.env` สำหรับ `${}` + env_file
- 🚨 **พบปัญหาจริง `$` ในค่า!** `.env` เครื่องนี้ `DJANGO_SECRET_KEY=...<secret>`
  - **python-dotenv (ไม่มี Docker)**: ได้ `...$<suffix>` เต็ม ๆ ใช้ได้
  - **Docker Compose**: สแกน `.env` เพื่อ interpolate `${}`/`$<suffix>` → `$<suffix>`→blank + `Could not...` ; web `DJANGO_SECRET_KEY` จะได้ `...<secret-prefix>` (**secret ต่างจากแบบไม่ใช้ Docker**!)
  - **ทางแก้ (เลือก 1):** (ก) **สร้าง `DJANGO_SECRET_KEY` ใหม่ที่ไม่มี `$`** (แนะนำ, ได้ Django `get_random_secret_key()`; แล้ว invalidate session เดิม), (ข) เขียน `$$<suffix>` ใน `.env` **เฉพาะแบบ compose** (แต่ python-dotenv แบบไม่ compose จะได้ `$$<suffix>` ผิด!), (ค) **`.env.docker` แยก compose-only + `env_file` + `COMPOSE_DISABLE_ENV_FILE=1`**, (ง) `POSTGRES_PASSWORD_FILE`/secrets, (จ) `POSTGRES_PASSWORD` แยกไม่ใช้ `DB_PASSWORD` เดียว
  - `docker build` สำเร็จแต่ **ยังไม่ได้ `docker compose up` + เทสต์ใน container**; `docker compose config` ผ่านเมื่อ `DB_PASSWORD`/`DJANGO_SECRET_KEY` ตั้งแล้ว; ต้อง verify เอง + ไม่ใช้ production secret ทดสอบ
- **โปรเจกต์ยังไม่ใช่ git repo** — Docker ไม่ใช่ version control; ควร `git init` + backup ก่อน deploy
- ไม่ได้แตะ `requirements` ยกเว้น **เพิ่ม `gunicorn`**, ไม่แตะ DB/model/กฎ production


