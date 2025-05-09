import os
import uuid
import subprocess
import time
import json
from flask import Flask, request, jsonify, Response
from flask_cors import CORS
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
import boto3
from botocore.exceptions import NoCredentialsError
from celery.result import AsyncResult
from backend.celery_worker import make_celery
from backend.tasks import convert_file_task  # Import the task from tasks.py

# Load environment variables from .env file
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

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024  # 1 GB limit
CORS(app, resources={r"/*": {"origins": "*"}})  # Allows frontend to communicate with backend

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "storage")
# UPLOAD_FOLDER = "storage"
CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Add Celery configuration
app.config['CELERY_BROKER_URL'] = redis_url
app.config['CELERY_RESULT_BACKEND'] = redis_url
celery = make_celery(app)

VALID_CONVERSION_TYPES = [
    "DOC-TO-XLSX",
    "PDF-TO-XLSX",
    "HTML-TO-XLSX",
    "JSON-TO-XLSX",
    "PO-TO-XLSX",
    "TMX-TO-XLSX",
    "XLS-TO-XLSX",
    "XLSX-TO-JSON",
]

@app.route('/')
def index():
    return "Welcome to the HQLS Converter API"

@app.route('/upload', methods=['POST'])
def upload_files():
    try:
        # Get the uploaded files and conversion type
        files = request.files.getlist("files")
        conversion_type = request.form.get("conversion_type")

        # Debugging: Log the received conversion type
        print(f"Received conversion type: {conversion_type}")

        # Validate conversion type
        if not conversion_type or conversion_type not in VALID_CONVERSION_TYPES:
            return jsonify({"error": f"Invalid or missing conversion type: {conversion_type}"}), 400

        # Validate file count
        if len(files) > 50:
            return jsonify({"error": "Too many files. Maximum upload limit is 50 files."}), 400

        # Validate file size (50 MB limit per file)
        MAX_FILE_SIZE_MB = 50
        MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024
        for file in files:
            if file.content_length > MAX_FILE_SIZE_BYTES:
                return jsonify({"error": f"File {file.filename} exceeds the 50 MB size limit."}), 400

        # Prepare the file batch
        file_batch = []
        for file in files:
            # Secure the filename
            filename = secure_filename(file.filename)
            s3_key = f"uploads/{uuid.uuid4()}_{filename}"
            print(f"Uploading file {filename} to S3 with key {s3_key}")

            # Upload the file to S3
            try:
                s3_client.upload_fileobj(file.stream, AWS_S3_BUCKET_NAME, s3_key)
                s3_url = f"https://{AWS_S3_BUCKET_NAME}.s3.{AWS_REGION}.amazonaws.com/{s3_key}"
                print(f"File uploaded to S3: {s3_url}")
                file_batch.append({"filename": filename, "s3_url": s3_url})
            except NoCredentialsError as e:
                return jsonify({"error": f"Failed to upload file to S3: {str(e)}"}), 500

        # Debugging: Log the file batch
        print(f"File batch: {file_batch}")

        # Trigger the Celery task with the batch
        task = convert_file_task.delay(file_batch, conversion_type)

        # Debugging: Log the task ID
        print(f"Triggered Celery task with ID: {task.id}")

        # Return the job ID and file batch to the frontend
        return jsonify({"job_id": task.id, "file_batch": file_batch}), 202

    except Exception as e:
        print(f"Error in /upload: {str(e)}")
        return jsonify({"error": "An error occurred while processing the upload."}), 500

@app.route('/delete', methods=['POST'])
def delete_files():
    """Deletes multiple files from S3."""
    try:
        # Get the list of S3 keys from the request
        data = request.get_json()
        s3_keys = data.get("s3_keys", [])

        # Debugging: Log the received S3 keys
        print(f"Received request to delete files with S3 keys: {s3_keys}")

        if not s3_keys:
            return jsonify({"error": "No S3 keys provided."}), 400

        # Delete each file from S3
        results = []
        for s3_key in s3_keys:
            try:
                s3_client.delete_object(Bucket=AWS_S3_BUCKET_NAME, Key=s3_key)
                print(f"File with S3 key {s3_key} deleted successfully.")
                results.append({"s3_key": s3_key, "status": "deleted"})
            except Exception as e:
                print(f"Failed to delete file with S3 key {s3_key}. Error: {str(e)}")
                results.append({"s3_key": s3_key, "status": "failed", "error": str(e)})

        return jsonify({"results": results}), 200
    except Exception as e:
        print(f"Error deleting files from S3: {str(e)}")
        return jsonify({"error": f"Error deleting files: {str(e)}"}), 500

@app.route('/status/<job_id>', methods=['GET'])
def get_status(job_id):
    """Check the status of a background task."""
    try:
        print(f"Checking status for job ID: {job_id}")
        task = AsyncResult(job_id, app=celery)

        # Check the task state
        if task.state == 'PENDING':
            response = {"status": "PENDING", "result": []}  # Return an empty result for pending tasks
        elif task.state == 'SUCCESS':
            # Handle batch results (list of S3 URLs)
            s3_urls = task.result  # Expecting a list of URLs
            response = {"status": "SUCCESS", "result": s3_urls}
        elif task.state == 'FAILURE':
            response = {"status": "FAILURE", "error": str(task.info), "result": []}
        else:
            response = {"status": task.state, "result": []}

        return jsonify(response)

    except Exception as e:
        print(f"Error checking status for job ID {job_id}: {str(e)}")
        return jsonify({"error": f"An error occurred while checking the status: {str(e)}"}), 404

def convert_files(files, conversion_type):
    """Converts files based on the conversion type."""
    converted_files = []
    for file in files:
        input_path = os.path.join(UPLOAD_FOLDER, file)
        output_file = f"{os.path.splitext(file)[0]}.xlsx"
        output_path = os.path.join(UPLOAD_FOLDER, output_file)
        
        script_path = CONVERSION_SCRIPTS_FOLDER
        
        if conversion_type == "DOC-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "doc-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "PDF-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "pdf-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "HTML-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "html-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "JSON-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "json-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "PO-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "po-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "TMX-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "tmx-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "XLS-TO-XLSX":
            result = subprocess.run(["python", os.path.join(script_path, "xls-to-xlsx.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        elif conversion_type == "XLSX-TO-JSON":
            result = subprocess.run(["python", os.path.join(script_path, "xlsx-to-json.py"), input_path, output_path])
            if result.returncode != 0:
                raise RuntimeError(f"Conversion failed for file: {file}")
        
        if os.path.exists(output_path):
            converted_files.append(output_file)
            print(f"Conversion successful: {output_file}")  # Add this line for logging
        else:
            print(f"Conversion failed for file: {file}")

    return converted_files

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=True)
