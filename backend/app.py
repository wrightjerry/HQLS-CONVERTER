from flask import Flask, request, jsonify, send_from_directory, after_this_request
from flask_cors import CORS
import os
import subprocess

app = Flask(__name__)
CORS(app)  # Allows frontend to communicate with backend

UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), "storage")
# UPLOAD_FOLDER = "storage"
CONVERSION_SCRIPTS_FOLDER = os.path.join(os.path.dirname(__file__), "services")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Dictionary to track the mapping of output files to input files
file_mapping = {}

@app.route('/')
def index():
    return "Welcome to the HQLS Converter API"

@app.route('/upload', methods=['POST'])
def upload_files():
    files = request.files.getlist("files")
    conversion_type = request.form.get("conversion_type")
    uploaded_files = []

    for file in files:
        file_path = os.path.join(UPLOAD_FOLDER, file.filename)
        file.save(file_path)
        uploaded_files.append(file.filename)
        print(f"Uploaded file: {file.filename}")  # Add this line for logging

    converted_files = convert_files(uploaded_files, conversion_type)
    for input_file, output_file in zip(uploaded_files, converted_files):
        file_mapping[output_file] = input_file
        print(f"Converted file: {output_file}")  # Add this line for logging

    return jsonify({"files": converted_files})

@app.route('/download/<filename>', methods=['GET'])
def download_file(filename):
    """Handles file download."""
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return jsonify({"error": "File not found"}), 404

    @after_this_request
    def remove_file(response):
        try:
            # Remove the output file
            os.remove(file_path)
            # Remove the corresponding input file
            input_filename = file_mapping.get(filename)
            if input_filename:
                input_file_path = os.path.join(UPLOAD_FOLDER, input_filename)
                if os.path.exists(input_file_path):
                    os.remove(input_file_path)
                # Remove the mapping entry
                del file_mapping[filename]
        except Exception as e:
            print(f"Error removing file {filename}: {e}")
        return response

    return send_from_directory(UPLOAD_FOLDER, filename)

def convert_files(files, conversion_type):
    """Converts files based on the conversion type."""
    converted_files = []
    for file in files:
        input_path = os.path.join(UPLOAD_FOLDER, file)
        output_file = f"{os.path.splitext(file)[0]}.xlsx"
        output_path = os.path.join(UPLOAD_FOLDER, output_file)
        
        script_path = CONVERSION_SCRIPTS_FOLDER
        
        if conversion_type == "DOC-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "doc-to-xlsx.py"), input_path, output_path])
        elif conversion_type == "PDF-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "pdf-to-xlsx.py"), input_path, output_path])
        elif conversion_type == "HTML-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "html-to-xlsx.py"), input_path, output_path])
        elif conversion_type == "JSON-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "json-to-xlsx.py"), input_path, output_path])
        elif conversion_type == "PO-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "po-to-xlsx.py"), input_path, output_path])
        elif conversion_type == "TMX-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "tmx-to-xlsx.py"), input_path, output_path])
        elif conversion_type == "XLS-TO-XLSX":
            subprocess.run(["python", os.path.join(script_path, "xls-to-xlsx.py"), input_path, output_path])
        
        if os.path.exists(output_path):
            converted_files.append(output_file)
            print(f"Conversion successful: {output_file}")  # Add this line for logging
        else:
            print(f"Conversion failed for file: {file}")

    return converted_files

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=True)