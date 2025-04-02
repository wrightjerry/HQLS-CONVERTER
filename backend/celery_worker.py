import os
from celery import Celery

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
if redis_url.startswith("rediss://") and "ssl_cert_reqs" not in redis_url:
    redis_url += "?ssl_cert_reqs=CERT_NONE"

def make_celery(app):
    celery = Celery(app.import_name, broker=redis_url)
    celery.conf.update(app.config)

    # Explicitly set the result backend
    celery.conf.result_backend = redis_url

    # Task time limits
    celery.conf.task_soft_time_limit = 300  # 5 minutes
    celery.conf.task_time_limit = 360  # 6 minutes

    return celery