##########################################################################################  
# SCRIPT TO EXTRACT VALUES FROM JSON FILE (CONTAINING NESTED DICTIONARIES) AND SAVE THEM TO XLSX FILE
##########################################################################################
import json
import os
from openpyxl import Workbook
import sys
import re

def extract_values(data, parent_key=''):
    """
    Recursively extract all key-value pairs from a nested JSON object.
    :param data: The JSON data (dict or list).
    :param parent_key: The base key string for nested keys.
    :return: A list of tuples containing key-value pairs.
    """
    values = []

    if isinstance(data, dict):
        for key, value in data.items():
            full_key = f"{parent_key}.{key}" if parent_key else key
            values.extend(extract_values(value, full_key))
    elif isinstance(data, list):
        for index, item in enumerate(data):
            full_key = f"{parent_key}[{index}]"
            values.extend(extract_values(item, full_key))
    else:
        values.append((parent_key, data))

    return values

def validate_and_correct_json(content):
    """
    Validate and correct JSON content.
    :param content: The JSON content as a string.
    :return: The corrected JSON data or None if invalid.
    """
    try:
        # Try to load the JSON content
        data = json.loads(content)
        return data
    except json.JSONDecodeError as e:
        print(f"JSONDecodeError: {e}")
        # Attempt to correct common issues
        try:
            # Remove trailing commas
            content = re.sub(r',\s*([\]}])', r'\1', content)
            # Ensure property names are enclosed in double quotes
            content = re.sub(r'([{\s,])(\w+)(\s*:\s*)', r'\1"\2"\3', content)
            # Ensure property values are enclosed in double quotes if they are strings
            content = re.sub(r'(:\s*)(\w+)([\s,}])', r'\1"\2"\3', content)
            # Try to load the corrected JSON content
            data = json.loads(content)
            return data
        except json.JSONDecodeError as e:
            print(f"Failed to correct JSON: {e}")
            return None

def json_to_excel(input_file_path, output_file_path):
    """
    Convert a JSON file to an Excel file with extracted key-value pairs.
    :param input_file_path: Path to the input JSON file.
    :param output_file_path: Path to the output Excel file.
    """
    try:
        with open(input_file_path, 'r', encoding='utf-8') as json_file:
            content = json_file.read()
            data = validate_and_correct_json(content)
            if data is None:
                print(f"Skipping invalid JSON file: {input_file_path}")
                return

            all_values = extract_values(data)

            # Write extracted key-value pairs to an Excel file
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Extracted Values"
            sheet.append(["Key", "Value"])  # Add column titles
            for key, value in all_values:
                sheet.append([key, value])

            workbook.save(output_file_path)
            print(f"Processed {input_file_path} and saved to {output_file_path}")
    except Exception as e:
        print(f"An error occurred while processing {input_file_path}: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python json-to-xlsx.py <input_json_path> <output_excel_path>")
        sys.exit(1)

    input_json_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    json_to_excel(input_json_path, output_excel_path)