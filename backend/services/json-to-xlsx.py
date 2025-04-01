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
        # Convert dictionary values to a list
        data = list(data.values())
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
    Attempts to fix common formatting issues such as:
      - Trailing commas
      - Unquoted property names (even with hyphens)
      - Unquoted string values (unless they are true, false, null, or numbers)
      - Single quotes instead of double quotes
    :param content: The JSON content as a string.
    :return: The corrected JSON data or None if invalid.
    """
    try:
        # First try loading as-is
        return json.loads(content)
    except json.JSONDecodeError as e:
        print(f"JSONDecodeError: {e}")
    
    # Remove trailing commas
    content = re.sub(r',\s*([\]}])', r'\1', content)
    
    # Replace single quotes with double quotes
    content = re.sub(r"'", r'"', content)
    
    # Ensure property names are enclosed in double quotes.
    # This regex now matches keys with letters, digits, underscores, hyphens, etc.
    content = re.sub(r'([{,]\s*)([A-Za-z0-9_\-]+)(\s*:)', r'\1"\2"\3', content)
    
    # For property values that are unquoted words, add quotes if they are not true, false, null, or a number.
    def quote_value(match):
        prefix = match.group(1)
        value = match.group(2)
        suffix = match.group(3)
        # Leave booleans, null, and numeric values as is.
        if value in ['true', 'false', 'null']:
            return match.group(0)
        try:
            float(value)
            return match.group(0)
        except ValueError:
            return f'{prefix}"{value}"{suffix}'
    
    content = re.sub(r'(:\s*)([A-Za-z0-9_\-]+)([\s,}])', quote_value, content)
    
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        print(f"Failed to correct JSON: {e}")
        return None

def json_to_excel(input_file_path, output_file_path):
    """
    Convert a JSON file to an Excel file with 'source' and 'target' values in separate columns.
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

            # Ensure the data is a list of dictionaries
            if not isinstance(data, list):
                print(f"Expected a list of objects in the JSON file: {input_file_path}")
                return

            # Write 'source' and 'target' values to an Excel file
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Extracted Values"
            sheet.append(["Source", "Target"])  # Column titles

            for item in data:
                source = item.get("source", "")  # Get 'source' value or empty string if missing
                target = item.get("target", "")  # Get 'target' value or empty string if missing
                sheet.append([source, target])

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