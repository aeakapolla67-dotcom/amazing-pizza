"""
Delete payment slip images for finished orders older than SLIP_RETENTION_DAYS.

The slip's job (OCR auto-verify) is done the moment it's uploaded — after an
order is finished (completed/cancelled) and enough time has passed for any
payment dispute to surface, there's no reason to keep the image file taking
up storage. The Order record and everything else about it (amount, status,
history) is untouched — only the uploaded image is removed.

Only completed/cancelled orders are eligible, and only once SLIP_RETENTION_DAYS
has passed since the order was placed — an order still pending/paid/shipping
is never touched, no matter how old, since its slip may still be needed.

Run manually:
    python manage.py cleanup_old_slips
    python manage.py cleanup_old_slips --dry-run     # preview only, deletes nothing
    python manage.py cleanup_old_slips --days 60      # override retention window

Schedule it (Windows Task Scheduler — daily is enough):
    Program:   D:\\projectend3\\.venv\\Scripts\\python.exe
    Arguments: manage.py cleanup_old_slips
    Start in:  D:\\projectend3
"""
import logging

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from products.models import Order

logger = logging.getLogger(__name__)

FINISHED_STATUSES = ("completed", "cancelled")


class Command(BaseCommand):
    help = "Delete payment slip images for finished orders older than SLIP_RETENTION_DAYS"

    def add_arguments(self, parser):
        parser.add_argument(
            "--days", type=int, default=None,
            help="Override SLIP_RETENTION_DAYS from settings for this run",
        )
        parser.add_argument(
            "--dry-run", action="store_true",
            help="Show what would be deleted without actually deleting anything",
        )

    def handle(self, *args, **options):
        retention_days = options["days"] if options["days"] is not None else getattr(settings, "SLIP_RETENTION_DAYS", 30)
        dry_run = options["dry_run"]

        cutoff = timezone.now() - timezone.timedelta(days=retention_days)

        candidates = Order.objects.filter(
            status__in=FINISHED_STATUSES,
            created_at__lt=cutoff,
        ).exclude(payment_slip="").exclude(payment_slip__isnull=True)

        count = 0
        for order in candidates:
            if not order.payment_slip:
                continue
            self.stdout.write(f"{'[DRY RUN] would delete' if dry_run else 'Deleting'} slip for order #PX{order.id} (status={order.status}, created={order.created_at.date()})")
            if not dry_run:
                order.payment_slip.delete(save=True)
                logger.info("Deleted payment slip for order #PX%s (retention: %s days)", order.id, retention_days)
            count += 1

        if dry_run:
            self.stdout.write(self.style.WARNING(f"[DRY RUN] {count} slip(s) would be deleted. Nothing was actually removed."))
        else:
            self.stdout.write(self.style.SUCCESS(f"Deleted {count} slip(s) older than {retention_days} days."))
