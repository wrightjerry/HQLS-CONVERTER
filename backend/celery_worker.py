import os
import logging
from celery import Celery
from celery.signals import after_task_publish, task_failure, task_success, worker_ready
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
    celery.conf.worker_prefetch_multiplier = 1  # Process one task at a time
    celery.conf.task_acks_late = True  # Acknowledge tasks only after successful execution


    # Result expiration
    celery.conf.result_expires = 3600  # 1 hour (3600 seconds)

    return celery

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@worker_ready.connect
def worker_ready_handler(sender, **kwargs):
    logger.info("Celery worker is ready and connected to the broker.")

@after_task_publish.connect
def task_sent_handler(sender=None, headers=None, body=None, **kwargs):
    logger.info(f"Task {sender} has been sent to the broker.")

@task_success.connect
def task_success_handler(sender=None, result=None, **kwargs):
    logger.info(f"Task {sender.name} completed successfully with result: {result}")

@task_failure.connect
def task_failure_handler(sender=None, exception=None, traceback=None, **kwargs):
    logger.error(f"Task {sender.name} failed with exception: {exception}")

