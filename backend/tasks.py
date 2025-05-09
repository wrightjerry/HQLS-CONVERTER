import os
import subprocess
import requests  # To handle file downloads
from celery import Celery
import boto3  # AWS S3 SDK
from botocore.exceptions import NoCredentialsError
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

AWS_ACCESS_KEY_ID = os.getenv("AWS_ACCESS_KEY_ID")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY")
AWS_REGION = os.getenv("AWS_REGION")
AWS_S3_BUCKET_NAME = os.getenv("AWS_S3_BUCKET_NAME")

s3_client = boto3.client(
    "s3",
    aws_access_key_id=AWS_ACCESS_KEY_ID,
    aws_secret_access_key=AWS_SECRET_ACCESS_KEY,
    region_name=AWS_REGION,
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

# Define a mapping of valid conversion types to script names
VALID_CONVERSION_TYPES = {
    "doc-to-xlsx": "doc-to-xlsx.py",
    "html-to-xlsx": "html-to-xlsx.py",
    "json-to-xlsx": "json-to-xlsx.py",
    "pdf-to-xlsx": "pdf-to-xlsx.py",
    "tmx-to-xlsx": "tmx-to-xlsx.py",
    "xls-to-xlsx": "xls-to-xlsx.py",
    "xlsx-to-json": "xlsx-to-json.py",  # Add this explicitly
    "po-to-xlsx": "po-to-xlsx.py",      # Added this explicitly
}

@celery.task(bind=True)
def convert_file_task(self, file_batch, conversion_type):
    """
    Processes a batch of files for conversion and uploads to S3.
    :param file_batch: List of dictionaries containing 'filename' and 's3_url'.
    :param conversion_type: The type of conversion to perform (e.g., DOC-TO-XLSX).
     :return: List of dictionaries with 'filename' and 's3_url'.
    """
    print(f"Received file batch: {file_batch}")
    print(f"Received conversion type: {conversion_type}")
    
    s3_urls = []
    converted_files = []  # Store filenames and S3 URLs together
    try:
        for file_info in file_batch:
            filename = file_info['filename']
            s3_url = file_info['s3_url']

            # Step 1: Download the file from S3
            input_path = os.path.join(UPLOAD_FOLDER, filename)
            response = requests.get(s3_url)
            if response.status_code != 200:
                raise RuntimeError(f"Failed to download file from S3: {s3_url}")
            with open(input_path, "wb") as f:
                f.write(response.content)
            print(f"File downloaded from S3 to: {input_path}")

            # Step 2: Define the output file path based on conversion type
            if conversion_type.lower() == "xlsx-to-json":
                output_file = f"{os.path.splitext(filename)[0]}.json"  # Use .json for XLSX-TO-JSON
            else:
                output_file = f"{os.path.splitext(filename)[0]}.xlsx"  # Default to .xlsx for other types
            output_path = os.path.join(UPLOAD_FOLDER, output_file)

            # Step 3: Determine the script path using the mapping
            script_name = VALID_CONVERSION_TYPES.get(conversion_type.lower())
            if not script_name:
                raise ValueError(f"Invalid conversion type: {conversion_type}. Supported types: {list(VALID_CONVERSION_TYPES.keys())}")
            
            script_path = os.path.join(CONVERSION_SCRIPTS_FOLDER, script_name)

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

            # Step 6: Upload the output file to S3
            s3_key = f"converted/{output_file}"
            try:
                s3_client.upload_file(output_path, AWS_S3_BUCKET_NAME, s3_key)
                s3_url = f"https://{AWS_S3_BUCKET_NAME}.s3.{AWS_REGION}.amazonaws.com/{s3_key}"
                print(f"File uploaded to S3: {s3_url}")
                converted_files.append({"filename": output_file, "s3_url": s3_url})  # Append filename and S3 URL
            except NoCredentialsError as e:
                raise RuntimeError(f"Failed to upload file to S3: {str(e)}")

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

        # Step 8: Return the list of converted files
        return converted_files

    except Exception as e:
        print(f"Error in convert_file_task: {str(e)}")
        self.retry(exc=e, countdown=10, max_retries=3)  # Retry the task up to 3 times
        raise
