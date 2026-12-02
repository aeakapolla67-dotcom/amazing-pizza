"""Small fire-and-forget helpers for work that must not block a request.

The project does not ship a full Celery/Redis stack, so notification jobs use a
bounded ThreadPoolExecutor. They are scheduled via ``transaction.on_commit`` so
they only run after the order is safely persisted. All jobs close stale DB
connections on entry/exit to stay safe with Django's per-thread connections.
"""
import logging
from concurrent.futures import ThreadPoolExecutor

from django.db import close_old_connections

logger = logging.getLogger(__name__)

_executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="pizza-notify")


def run_in_background(fn, *args, **kwargs):
    """Submit ``fn`` to the worker pool; swallow and log its exceptions."""

    def job():
        close_old_connections()
        try:
            fn(*args, **kwargs)
        except Exception:
            logger.exception("Background task %s failed", getattr(fn, "__name__", fn))
        finally:
            close_old_connections()

    return _executor.submit(job)
