#!/bin/sh
# Amazing Pizza entrypoint — migrate + collectstatic (+ optional seed) แล้วรัน command
set -e

# รอ DB พร้อมแบบเร็ว ๆ (healthcheck ของ compose ช่วยอีกชั้น)
python - <<'PY'
import os, sys, time
for attempt in range(30):
    try:
        from django.db import connection
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        import django
        django.setup()
        connection.ensure_connection()
        print("DB ready")
        break
    except Exception as exc:  # noqa: BLE001
        print(f"waiting for DB... ({attempt + 1}/30) {exc}")
        time.sleep(2)
else:
    print("DB not ready", file=sys.stderr)
    sys.exit(1)
PY

python manage.py migrate --noinput

# shared rate-limit cache when CACHE_BACKEND=db (production)
if [ "${CACHE_BACKEND:-locmem}" = "db" ] || [ "${CACHE_BACKEND:-locmem}" = "database" ]; then
    python manage.py createcachetable
fi

python manage.py collectstatic --noinput || echo "collectstatic warning (continuing)"

# optional: seed assumed cost settings (idempotent); defaults work without it
if [ "${SEED_ASSUMED_COSTS:-0}" = "1" ]; then
    echo "seeding assumed costs..."
    python manage.py seed_assumed_costs || echo "seed_assumed_costs warning (continuing)"
fi

# seed ตัวอย่างเมื่อ SEED_PRODUCTS=1
if [ "${SEED_PRODUCTS:-0}" = "1" ]; then
    echo "seeding products..."
    python seed_products.py || echo "seed warning (continuing)"
fi

# easyocr ต้องดาวน์โหลดโมเดลครั้งแรก (เชื่อมเน็ต) ; volume /app/.easyocr เก็บ cache
exec "$@"
