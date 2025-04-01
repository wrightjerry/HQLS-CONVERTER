from flask import Flask, request, jsonify, send_from_directory, after_this_request
from flask_cors import CORS
import os
import uuid
import subprocess
from werkzeug.utils import secure_filename
from backend.celery_worker import make_celery
from celery.result import AsyncResult
from backend.tasks import convert_file_task  # Import the task from tasks.py


app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024 * 1024  # 1 GB limit
CORS(app)  # Allows frontend to communicate with backend

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "storage")
# UPLOAD_FOLDER = "storage"
CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Add Celery configuration
app.config['CELERY_BROKER_URL'] = 'redis://localhost:6379/0'
app.config['CELERY_RESULT_BACKEND'] = 'redis://localhost:6379/0'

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
    files = request.files.getlist("files")
    conversion_type = request.form.get("conversion_type")
    
    # Validate conversion type and number of files
    if conversion_type not in VALID_CONVERSION_TYPES:
        return jsonify({"error": f"Invalid conversion type: {conversion_type}"}), 400
    if len(files) > 50:
        return jsonify({"error": "Too many files. Maximum upload limit is 50 files."}), 400

    job_ids = []    
    for file in files:
        # Quickly save the file using a secure filename
        filename = secure_filename(file.filename)  
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        file.save(file_path)

        output_file = f"{os.path.splitext(filename)[0]}.xlsx"
        output_path = os.path.join(UPLOAD_FOLDER, output_file)
        file_mapping[output_file] = filename

        # Offload file conversion to Celery immediately
        job = convert_file_task.apply_async(args=[file_path, output_path, conversion_type])
        job_ids.append(job.id)
    
    # Immediately return the job IDs so the client can poll for status
    return jsonify({"job_ids": job_ids}), 202

@app.route('/download/<filename>', methods=['GET'])
def download_file(filename):
    """Handles file download."""
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    print(f"Download requested for: {file_path}")  # Log the file path

    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")  # Log missing file
        return jsonify({"error": "File not found"}), 404

    return send_from_directory(UPLOAD_FOLDER, filename)

@app.route('/delete/<filename>', methods=['DELETE'])
def delete_file(filename):
    """Deletes a file (output or input) after it has been downloaded."""
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    print(f"Delete requested for: {file_path}")  # Log the file path

    if os.path.exists(file_path):
        try:
            # Delete the requested file (output file)
            os.remove(file_path)
            print(f"Deleted file: {file_path}")  # Log successful deletion

            # Check if there is a corresponding input file in file_mapping
            input_filename = file_mapping.pop(filename, None)
            if input_filename:
                input_file_path = os.path.join(UPLOAD_FOLDER, input_filename)
                if os.path.exists(input_file_path):
                    os.remove(input_file_path)
                    print(f"Deleted input file: {input_file_path}")

            return jsonify({"message": f"Deleted file: {filename}"}), 200
        except Exception as e:
            print(f"Error deleting file: {file_path}, {str(e)}")
            return jsonify({"error": f"Failed to delete file: {filename}"}), 500
    else:
        print(f"File not found: {file_path}")  # Log missing file
        return jsonify({"error": "File not found"}), 404

@app.route('/status/<job_id>', methods=['GET'])
def get_status(job_id):
    """Check the status of a background task."""
    task = AsyncResult(job_id, app=celery)
    if task.state == 'PENDING':
        response = {"status": "PENDING"}
    elif task.state == 'SUCCESS':
        response = {"status": "SUCCESS", "result": task.result}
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