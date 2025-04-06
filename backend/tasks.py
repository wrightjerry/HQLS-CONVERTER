import os
import subprocess
import requests  # To handle file downloads from Cloudinary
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

@celery.task(bind=True)
def convert_file_task(self, file_batch, conversion_type):
    """
    Processes a batch of files for conversion.
    :param file_batch: List of dictionaries containing 'filename', 'cloudinary_url', and 'public_id'.
    :param conversion_type: The type of conversion to perform (e.g., DOC-TO-XLSX).
    :return: List of Cloudinary URLs for the converted files.
    """

    # Debugging: Log the received arguments
    print(f"Received file batch: {file_batch}")
    print(f"Received conversion type: {conversion_type}")
    
    cloudinary_urls = []
    try:
        for file_info in file_batch:
            filename = file_info['filename']
            cloudinary_url = file_info['cloudinary_url']

            # Step 1: Download the file from Cloudinary
            input_path = os.path.join(UPLOAD_FOLDER, filename)
            response = requests.get(cloudinary_url)
            if response.status_code != 200:
                raise RuntimeError(f"Failed to download file from Cloudinary: {cloudinary_url}")
            with open(input_path, "wb") as f:
                f.write(response.content)
            print(f"File downloaded from Cloudinary to: {input_path}")

            # Step 2: Define the output file path
            output_file = f"{os.path.splitext(filename)[0]}.xlsx"  # Retain the original name with .xlsx extension
            output_path = os.path.join(UPLOAD_FOLDER, output_file)

            # Step 3: Determine the script path
            normalized_conversion_type = conversion_type.lower().replace("-to-xlsx", "")
            script_path = os.path.join(CONVERSION_SCRIPTS_FOLDER, f"{normalized_conversion_type}-to-xlsx.py")

            if not os.path.exists(script_path):
                raise FileNotFoundError(f"Conversion script not found: {script_path}")
            print(f"Using conversion script: {script_path}")

            # Step 4: Run the conversion script
            result = subprocess.run(["python", script_path, input_path, output_path], capture_output=True, text=True)
            if result.stdout:
                print(f"Subprocess output: {result.stdout}")
            if result.stderr:
                print(f"Subprocess error: {result.stderr}")

            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for {input_path} with error: {result.stderr}")

            # Step 5: Check if the output file exists
            if not os.path.exists(output_path):
                raise FileNotFoundError(f"Output file not created: {output_path}")

            # Step 6: Upload the output file to Cloudinary with the same name as the input file
            public_id = os.path.splitext(filename)[0]  # Use the original file name without the extension
            cloudinary_response = cloudinary.uploader.upload(
                output_path,
                resource_type="raw",
                public_id=public_id  # Specify the public ID to retain the original name
            )
            cloudinary_url = cloudinary_response.get("secure_url")
            print(f"File uploaded to Cloudinary: {cloudinary_url}")
            cloudinary_urls.append(cloudinary_url)

        # Step 7: Delete all local files after batch processing
        for file_info in file_batch:
            filename = file_info['filename']
            input_path = os.path.join(UPLOAD_FOLDER, filename)
            output_file = f"{os.path.splitext(filename)[0]}.xlsx"
            output_path = os.path.join(UPLOAD_FOLDER, output_file)

            # Delete the local output file
            try:
                if os.path.exists(output_path):
                    os.remove(output_path)
                    print(f"Deleted local output file: {output_path}")
            except Exception as e:
                print(f"Failed to delete local output file: {output_path}. Error: {str(e)}")

            # Delete the local input file
            try:
                if os.path.exists(input_path):
                    os.remove(input_path)
                    print(f"Deleted local input file: {input_path}")
            except Exception as e:
                print(f"Failed to delete local input file: {input_path}. Error: {str(e)}")

        # Step 8: Return the list of Cloudinary URLs
        return cloudinary_urls

    except Exception as e:
        print(f"Error in convert_file_task: {str(e)}")
        self.retry(exc=e, countdown=10, max_retries=3)  # Retry the task up to 3 times
        raise