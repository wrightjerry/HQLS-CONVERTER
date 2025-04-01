import os
from celery import Celery

def make_celery(app):
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    celery = Celery(app.import_name, broker=redis_url, backend=redis_url)
    celery.conf.update(app.config)
    return celery