"""Lightweight health check for load balancers / Docker / uptime monitors."""

import logging

from django.db import connection
from django.http import JsonResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

logger = logging.getLogger(__name__)


@never_cache
@require_http_methods(["GET", "HEAD"])
def healthz(request):
    """Return 200 only when the app can reach its PostgreSQL database."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Health check failed: %s", exc)
        return JsonResponse(
            {"status": "error", "database": "down"}, status=503
        )
    return JsonResponse({"status": "ok", "database": "up"})
