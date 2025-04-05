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
        files = request.files.getlist("files")
        conversion_type = request.form.get("conversion_type")

        # Validate conversion type
        if conversion_type not in VALID_CONVERSION_TYPES:
            return jsonify({"error": f"Invalid conversion type: {conversion_type}"}), 400

        # Validate file count
        if len(files) > 50:
            return jsonify({"error": "Too many files. Maximum upload limit is 50 files."}), 400

        job_ids = []
        for file in files:
            # Save the file to a temporary location
            filename = secure_filename(file.filename)
            temp_file_path = os.path.join(UPLOAD_FOLDER, filename)
            file.save(temp_file_path)  # Save file to disk instead of reading into memory

            # Queue the Celery task
            job = convert_file_task.apply_async(args=[filename, temp_file_path, conversion_type])
            job_ids.append(job.id)

        # Return job IDs immediately
        return jsonify({"job_ids": job_ids}), 202

    except Exception as e:
        print(f"Error in /upload: {str(e)}")
        return jsonify({"error": "An error occurred while processing the upload."}), 500

@app.route('/delete/<public_id>', methods=['DELETE'])
def delete_file(public_id):
    """Deletes a file from Cloudinary."""
    try:
        # Delete the file from Cloudinary
        response = cloudinary.uploader.destroy(public_id, resource_type="raw")
        if response.get("result") == "ok":
            return jsonify({"message": f"File with public ID {public_id} deleted successfully."}), 200
        else:
            return jsonify({"error": f"Failed to delete file with public ID {public_id}."}), 400
    except Exception as e:
        print(f"Error deleting file from Cloudinary: {str(e)}")
        return jsonify({"error": f"Error deleting file: {str(e)}"}), 500

@app.route('/status/<job_id>', methods=['GET'])
def get_status(job_id):
    """Check the status of a background task."""
    print(f"Checking status for job ID: {job_id}")
    task = AsyncResult(job_id, app=celery)
    print(task.state)
    print(task.info)
    print(task.result)
    if task.state == 'PENDING':
        response = {"status": "PENDING"}
    elif task.state == 'SUCCESS':
        cloudinary_url = task.result
        response = {"status": "SUCCESS", "result": cloudinary_url}
    elif task.state == 'FAILURE':
        response = {"status": "FAILURE", "error": str(task.info)}
    else:
        response = {"status": task.state}
    return jsonify(response)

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