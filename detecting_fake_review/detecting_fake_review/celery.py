import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'detecting_fake_review.settings')

app = Celery('detecting_fake_review')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

# Example beat schedule: run cleanup task daily at 03:05
app.conf.beat_schedule = {
    'cleanup-preload-daily': {
        'task': 'review.tasks.cleanup_preload_progress_task',
        'schedule': {
            'type': 'crontab',
            'minute': '5',
            'hour': '3'
        },
        'args': (),
    },
}
