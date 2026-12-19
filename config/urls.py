from django.contrib import admin
from django.shortcuts import render
from django.urls import path, include, re_path
from django.conf import settings
from django.conf.urls.static import static
from django.views.static import serve

from .health import healthz


def handler404(request, exception):
    return render(request, "products/404.html", status=404)

def handler500(request):
    return render(request, "products/500.html", status=500)


urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path("", include("products.urls")),
    # accounts.urls first so our own login/logout/register views win; any
    # path they don't define (google/login/, google/login/callback/, ...)
    # falls through to allauth.
    path("accounts/", include("accounts.urls")),
    path("accounts/", include("allauth.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
elif getattr(settings, "SERVE_MEDIA", False):
    # No reverse proxy (e.g. PaaS): let Django serve uploaded media.
    urlpatterns += [
        re_path(
            r"^media/(?P<path>.*)$",
            serve,
            {"document_root": settings.MEDIA_ROOT},
        )
    ]
