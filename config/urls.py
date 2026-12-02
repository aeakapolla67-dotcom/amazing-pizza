from django.contrib import admin
from django.shortcuts import render
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


def handler404(request, exception):
    return render(request, "products/404.html", status=404)

def handler500(request):
    return render(request, "products/500.html", status=500)


urlpatterns = [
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