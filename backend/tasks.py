import os
import subprocess
from celery import Celery

redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
if redis_url.startswith("rediss://") and "ssl_cert_reqs" not in redis_url:
    redis_url += "?ssl_cert_reqs=CERT_NONE"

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
    try:
        # Write the uploaded file to disk
        input_path = os.path.join(UPLOAD_FOLDER, filename)
        with open(input_path, 'wb') as f:
            f.write(file_data)
        print(f"File saved to: {input_path}")

        # Define output file path
        output_file = f"{os.path.splitext(filename)[0]}.xlsx"
        output_path = os.path.join(UPLOAD_FOLDER, output_file)

        # Determine the script path
        normalized_conversion_type = conversion_type.lower().replace("-to-xlsx", "")
        script_path = os.path.join(CONVERSION_SCRIPTS_FOLDER, f"{normalized_conversion_type}-to-xlsx.py")

        if not os.path.exists(script_path):
            raise FileNotFoundError(f"Conversion script not found: {script_path}")
        print(f"Using conversion script: {script_path}")

        # Run the conversion script
        result = subprocess.run(["python", script_path, input_path, output_path], capture_output=True, text=True)
        print(f"Subprocess output: {result.stdout}")
        print(f"Subprocess error: {result.stderr}")

        if result.returncode != 0:
            raise RuntimeError(f"Conversion failed for {input_path} with error: {result.stderr}")

        # Check if the output file exists
        if not os.path.exists(output_path):
            raise FileNotFoundError(f"Output file not created: {output_path}")

        print(f"Conversion successful: {output_file}")
        return output_file
    except Exception as e:
        print(f"Error in convert_file_task: {str(e)}")
        raise