from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta


class Command(BaseCommand):
    help = (
        "Cleanup old PreloadProgress records. Use --days to delete records older than N days, "
        "or --keep to retain the latest N records per key. If neither provided, defaults to --days=30."
    )

    def add_arguments(self, parser):
        parser.add_argument('--days', type=int, help='Delete records finished more than DAYS ago')
        parser.add_argument('--keep', type=int, help='Keep only the latest N records per key')

    def handle(self, *args, **options):
        days = options.get('days')
        keep = options.get('keep')

        try:
            from review.models import PreloadProgress
        except Exception as e:
            self.stderr.write('Could not import PreloadProgress model: %s' % e)
            return

        if days is None and keep is None:
            days = 30

        total_deleted = 0

        if days is not None:
            cutoff = timezone.now() - timedelta(days=days)
            qs = PreloadProgress.objects.filter(finished_at__isnull=False, finished_at__lt=cutoff)
            count = qs.count()
            qs.delete()
            total_deleted += count
            self.stdout.write(f'Deleted {count} records older than {days} days')

        if keep is not None and keep > 0:
            # For each distinct key, keep the latest `keep` records and delete the rest
            keys = PreloadProgress.objects.values_list('key', flat=True).distinct()
            for key in keys:
                qs = PreloadProgress.objects.filter(key=key).order_by('-finished_at', '-started_at')
                keep_ids = list(qs.values_list('id', flat=True)[:keep])
                to_delete = qs.exclude(id__in=keep_ids)
                cnt = to_delete.count()
                to_delete.delete()
                total_deleted += cnt
                if cnt:
                    self.stdout.write(f'For key={key}: deleted {cnt} older records, kept {keep}')

        if total_deleted == 0:
            self.stdout.write('No records deleted')
        else:
            self.stdout.write(f'Total deleted: {total_deleted}')
