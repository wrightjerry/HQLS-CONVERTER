import os
import subprocess
from celery import Celery

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
if redis_url.startswith("rediss://") and "ssl_cert_reqs" not in redis_url:
    redis_url += "?ssl_cert_reqs=CERT_REQUIRED"

celery = Celery(
    "tasks",
    broker=redis_url,
    backend=redis_url
)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "storage")
CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@celery.task
def convert_file_task(filename, file_data, conversion_type):
    # Write the uploaded file to disk first
    input_path = os.path.join(UPLOAD_FOLDER, filename)
    with open(input_path, 'wb') as f:
        f.write(file_data)
        
    output_file = f"{os.path.splitext(filename)[0]}.xlsx"
    output_path = os.path.join(UPLOAD_FOLDER, output_file)
    
    normalized_conversion_type = conversion_type.lower().replace("-to-xlsx", "")
    script_path = os.path.join(CONVERSION_SCRIPTS_FOLDER, f"{normalized_conversion_type}-to-xlsx.py")

    if not os.path.exists(script_path):
        raise FileNotFoundError(f"Conversion script not found: {script_path}")

    result = subprocess.run(["python", script_path, input_path, output_path])
    if result.returncode != 0:
        raise RuntimeError(f"Conversion failed for {input_path}")
    return output_file