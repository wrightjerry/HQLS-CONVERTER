from flask import Flask, request, jsonify, send_from_directory, after_this_request, Response
from flask_cors import CORS
import os
import uuid
import subprocess
from werkzeug.utils import secure_filename
from backend.celery_worker import make_celery
from celery.result import AsyncResult
from backend.tasks import convert_file_task  # Import the task from tasks.py
import cloudinary 
import cloudinary.uploader
import cloudinary.api
from dotenv import load_dotenv
import time
import json

# Load environment variables from .env file
load_dotenv()

cloudinary_cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME")
cloudinary_api_key = os.getenv("CLOUDINARY_API_KEY")
cloudinary_api_secret = os.getenv("CLOUDINARY_API_SECRET")

# Configure Cloudinary using the recommended method
cloudinary.config(
    cloud_name=cloudinary_cloud_name,
    api_key=cloudinary_api_key,
    api_secret=cloudinary_api_secret,
    secure=True
)

redis_url = os.getenv("REDIS_URL")
if redis_url.startswith("rediss://") and "ssl_cert_reqs" not in redis_url:
    redis_url += "?ssl_cert_reqs=CERT_NONE"

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024  # 1 GB limit
CORS(app)  # Allows frontend to communicate with backend

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "storage")
# UPLOAD_FOLDER = "storage"
CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Add Celery configuration
app.config['CELERY_BROKER_URL'] = redis_url
app.config['CELERY_RESULT_BACKEND'] = redis_url

celery = make_celery(app)

# Dictionary to track the mapping of output files to input files
file_mapping = {}

VALID_CONVERSION_TYPES = [
    "DOC-TO-XLSX",
    "PDF-TO-XLSX",
    "HTML-TO-XLSX",
    "JSON-TO-XLSX",
    "PO-TO-XLSX",
    "TMX-TO-XLSX",
    "XLS-TO-XLSX",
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

        # Prepare the file batch
        file_batch = []
        for file in files:
            # Secure the filename
            filename = secure_filename(file.filename)

            # Upload the file to Cloudinary
            cloudinary_response = cloudinary.uploader.upload(file, resource_type="raw")
            cloudinary_url = cloudinary_response.get("secure_url")
            public_id = cloudinary_response.get("public_id")  # Extract the public ID
            print(f"File uploaded to Cloudinary: {cloudinary_url}, Public ID: {public_id}")

            # Add the file info to the batch
            file_batch.append({"filename": filename, "cloudinary_url": cloudinary_url, "public_id": public_id})

        # Debugging: Log the file batch
        print(f"File batch: {file_batch}")

        # Trigger the Celery task with the batch
        task = convert_file_task.delay(file_batch, conversion_type)

        # Debugging: Log the task ID
        print(f"Triggered Celery task with ID: {task.id}")

        # Return the job ID and file batch (including public IDs) to the frontend
        return jsonify({"job_id": task.id, "file_batch": file_batch}), 202

    except Exception as e:
        print(f"Error in /upload: {str(e)}")
        return jsonify({"error": "An error occurred while processing the upload."}), 500

@app.route('/delete', methods=['POST', 'OPTIONS'])
def delete_files():
    """Deletes multiple files from Cloudinary."""
    try:
        # Handle CORS preflight request
        if request.method == 'OPTIONS':
            response = Response()
            response.headers["Access-Control-Allow-Origin"] = "*"
            response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"
            response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
            return response

        # Get the list of public IDs from the request
        data = request.get_json()
        public_ids = data.get("public_ids", [])

        # Debugging: Log the received public IDs
        print(f"Received request to delete files with public IDs: {public_ids}")

        if not public_ids:
            return jsonify({"error": "No public IDs provided."}), 400

        # Delete each file from Cloudinary
        results = []
        for public_id in public_ids:
            response = cloudinary.uploader.destroy(public_id, resource_type="raw")
            if response.get("result") == "ok":
                print(f"File with public ID {public_id} deleted successfully.")
                results.append({"public_id": public_id, "status": "deleted"})
            else:
                error_message = response.get("result", "Unknown error")
                print(f"Failed to delete file with public ID {public_id}. Error: {error_message}")
                results.append({"public_id": public_id, "status": "failed", "error": error_message})

        return jsonify({"results": results}), 200
    except Exception as e:
        print(f"Error deleting files from Cloudinary: {str(e)}")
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
            # Handle batch results (list of Cloudinary URLs)
            cloudinary_urls = task.result  # Expecting a list of URLs
            response = {"status": "SUCCESS", "result": cloudinary_urls}
        elif task.state == 'FAILURE':
            response = {"status": "FAILURE", "error": str(task.info), "result": []}
        else:
            response = {"status": task.state, "result": []}

        return jsonify(response)

    except Exception as e:
        print(f"Error checking status for job ID {job_id}: {str(e)}")
        return jsonify({"error": f"An error occurred while checking the status: {str(e)}"}), 500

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
        
        if os.path.exists(output_path):
            converted_files.append(output_file)
            print(f"Conversion successful: {output_file}")  # Add this line for logging
        else:
            print(f"Conversion failed for file: {file}")

    return converted_files

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5001))
    app.run(host='0.0.0.0', port=port, debug=True)