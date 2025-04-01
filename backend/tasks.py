import os
import subprocess
from celery import Celery

celery = Celery(
    "tasks",
    broker=os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
    backend=os.environ.get("REDIS_URL", "redis://localhost:6379/0")
)

CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")

@celery.task
def convert_file_task(input_path, output_path, conversion_type):
    """Background task to handle file conversion."""
    normalized_conversion_type = conversion_type.lower().replace("-to-xlsx", "")
    script_path = os.path.join(CONVERSION_SCRIPTS_FOLDER, f"{normalized_conversion_type}-to-xlsx.py")

    if not os.path.exists(script_path):
        raise FileNotFoundError(f"Conversion script not found: {script_path}")

    result = subprocess.run(["python", script_path, input_path, output_path])
    if result.returncode != 0:
        raise RuntimeError(f"Conversion failed for {input_path}")
    return output_path