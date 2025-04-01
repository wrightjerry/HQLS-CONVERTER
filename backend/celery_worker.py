import os
from celery import Celery

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
if redis_url.startswith("rediss://") and "ssl_cert_reqs" not in redis_url:
    redis_url += "?ssl_cert_reqs=CERT_REQUIRED"

def make_celery(app):
    celery = Celery(app.import_name, broker=redis_url, backend=redis_url)
    celery.conf.update(app.config)
    return celery