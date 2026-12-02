import os
import re
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django
django.setup()

from django.contrib.auth import get_user_model

User = get_user_model()
u, _ = User.objects.get_or_create(username="http_check_tmp")
u.is_staff = True
u.is_superuser = True
u.set_password("CheckTemp123!")
u.save()

try:
    base = "http://127.0.0.1:8000"
    jar = CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    html = op.open(base + "/accounts/login/", timeout=10).read().decode("utf-8", "ignore")
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html).group(1)
    data = urllib.parse.urlencode({
        "csrfmiddlewaretoken": token,
        "username": u.username,
        "password": "CheckTemp123!",
    }).encode()
    op.open(base + "/accounts/login/", data=data, timeout=10).read()
    page = op.open(base + "/admin-dashboard/", timeout=10).read().decode("utf-8", "ignore")
    start = page.find("Stats Cards")
    end = page.find("Status Badges")
    with open("http_dashboard_snippet.txt", "w", encoding="utf-8") as f:
        f.write(page[start:end])

    checks = {
        'href="/admin-dashboard/orders/"': 'href="/admin-dashboard/orders/"',
        'href="/admin-dashboard/orders/?status=pending"': 'href="/admin-dashboard/orders/?status=pending"',
        'href="/admin-dashboard/products/"': 'href="/admin-dashboard/products/"',
        'href="#chartCard"': 'href="#chartCard"',
        "switchChart('revenue')": "switchChart('revenue')",
        'id="chartCard"': 'id="chartCard"',
        'class="stat-card-modern ap-stat-link"': 'class="stat-card-modern ap-stat-link"',
    }
    for label, needle in checks.items():
        print(label, "=>", needle in page)
    print("leak ingredient =>", "วัตถุดิบ" in page)
finally:
    u.delete()
