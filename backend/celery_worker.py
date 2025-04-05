import os
from celery import Celery
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

cloudinary_cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
cloudinary_api_key = os.getenv("CLOUDINARY_API_KEY")
cloudinary_api_secret = os.getenv("CLOUDINARY_API_SECRET")

redis_url = os.getenv("REDIS_URL")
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

    # Worker settings
    # celery.conf.worker_prefetch_multiplier = 1

    # Result expiration
    celery.conf.result_expires = 3600  # 1 hour (3600 seconds)

    return celery