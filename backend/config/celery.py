import os
from celery import Celery
from celery.schedules import crontab

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('homeservice')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

app.conf.beat_schedule = {
    'publish-pending-reviews': {
        'task': 'apps.reviews.tasks.publish_pending_reviews',
        'schedule': crontab(minute='*/15'),
    },
    'expire-old-otps': {
        'task': 'apps.users.tasks.expire_old_otps',
        'schedule': crontab(minute='*/5'),
    },
    'auto-escalate-disputes': {
        'task': 'apps.disputes.tasks.auto_escalate_long_open_disputes',
        'schedule': crontab(minute=0, hour='*'),
    },
}
