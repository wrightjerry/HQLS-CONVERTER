import os
import subprocess
from celery import Celery
import cloudinary  # Import Cloudinary
import cloudinary.uploader  # Import Cloudinary uploader
import cloudinary.api
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

cloudinary_cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
cloudinary_api_key = os.getenv("CLOUDINARY_API_KEY")
cloudinary_api_secret = os.getenv("CLOUDINARY_API_SECRET")

cloudinary.config(
    cloud_name=cloudinary_cloud_name,
    api_key=cloudinary_api_key,
    api_secret=cloudinary_api_secret,
    secure=True
)

redis_url = os.getenv("REDIS_URL")
if redis_url.startswith("rediss://") and "ssl_cert_reqs" not in redis_url:
    redis_url += "?ssl_cert_reqs=CERT_NONE"
print(f"Redis URL: {redis_url}")

celery = Celery(
    "backend",
    broker=redis_url,
    backend=redis_url
)

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "storage")
CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

@celery.task
def convert_file_task(filename, file_data, conversion_type):
    try:
        # Write the uploaded file to disk temporarily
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

        # Upload the output file to Cloudinary
        cloudinary_response = cloudinary.uploader.upload(output_path, resource_type="raw")
        cloudinary_url = cloudinary_response.get("secure_url")

        # Return the Cloudinary URL
        print(f"File uploaded to Cloudinary: {cloudinary_url}")
        return cloudinary_url
    except Exception as e:
        print(f"Error in convert_file_task: {str(e)}")
        raise