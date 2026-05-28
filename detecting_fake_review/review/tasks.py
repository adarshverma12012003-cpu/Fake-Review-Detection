from celery import shared_task
from django.core.management import call_command
from django.utils import timezone


@shared_task
def cleanup_preload_progress_task(days=30, keep=None):
    """Celery task wrapper that runs the management command to cleanup progress records."""
    # Call the management command programmatically
    kwargs = []
    if days is not None:
        kwargs.extend(['--days', str(days)])
    if keep is not None:
        kwargs.extend(['--keep', str(keep)])
    call_command('cleanup_preload_progress', *kwargs)
    return {'status': 'ok', 'timestamp': timezone.now().isoformat()}
