##########################################################################################  
# SCRIPT TO EXTRACT VALUES FROM JSON FILE (CONTAINING NESTED DICTIONARIES) AND SAVE THEM TO XLSX FILE
##########################################################################################
import json
import os
from openpyxl import Workbook
import sys

def extract_values(data):
    """Recursively extract all values from a nested JSON object."""
    values = []

    if isinstance(data, dict):
        for value in data.values():
            values.extend(extract_values(value))
    elif isinstance(data, list):
        for item in data:
            values.extend(extract_values(item))
    else:
        values.append(data)

    return values

def json_to_excel(input_file_path, output_file_path):
    """
    Convert a JSON file to an Excel file with extracted values.
    :param input_file_path: Path to the input JSON file.
    :param output_file_path: Path to the output Excel file.
    """
    try:
        with open(input_file_path, 'r', encoding='utf-8') as json_file:
            data = json.load(json_file)
            all_values = extract_values(data)

            # Write extracted values to an Excel file
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Extracted Values"
            sheet.append(["Value"])  # Add column title
            for value in all_values:
                sheet.append([value])

            workbook.save(output_file_path)
            print(f"Processed {input_file_path} and saved to {output_file_path}")
    except json.JSONDecodeError:
        print(f"Skipping invalid JSON file: {input_file_path}")
    except Exception as e:
        print(f"An error occurred while processing {input_file_path}: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python json-to-xlsx.py <input_json_path> <output_excel_path>")
        sys.exit(1)

    input_json_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    json_to_excel(input_json_path, output_excel_path)