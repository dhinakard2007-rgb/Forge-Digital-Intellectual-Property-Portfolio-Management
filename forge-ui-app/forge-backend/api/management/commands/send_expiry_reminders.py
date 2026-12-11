from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from api.models import IPAsset
from api.views import EXPIRY_REMINDER_DAYS_BEFORE, send_expiry_reminder_email


class Command(BaseCommand):
    """
    Sends the "your IP asset expires in 3 days" email (plus a matching
    bell-icon notification) to the owner of every asset whose expiry_date
    is exactly EXPIRY_REMINDER_DAYS_BEFORE days from today and hasn't
    already had its reminder sent.

    Meant to be scheduled to run once a day, e.g.:
        0 8 * * *  cd /path/to/forge-backend && python manage.py send_expiry_reminders
    or as a daily Celery beat task in production.
    """
    help = 'Emails asset owners whose IP asset expires in 3 days (skips ones already reminded).'

    def handle(self, *args, **options):
        target_date = timezone.now().date() + timedelta(days=EXPIRY_REMINDER_DAYS_BEFORE)
        due = IPAsset.objects.filter(expiry_date=target_date, expiry_reminder_sent_at__isnull=True)

        sent_count = 0
        for asset in due:
            if send_expiry_reminder_email(asset):
                sent_count += 1
                self.stdout.write(self.style.SUCCESS(f'Sent expiry reminder for {asset.asset_id}'))
            else:
                self.stdout.write(f'Skipped {asset.asset_id} (no owner/email on file, or already sent)')

        self.stdout.write(self.style.SUCCESS(f'Done — sent {sent_count} expiry reminder email(s).'))
