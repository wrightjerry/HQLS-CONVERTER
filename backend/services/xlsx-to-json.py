import os
import json
from openpyxl import load_workbook
import sys

def xlsx_to_json(input_file_path, output_file_path):
    """
    Convert an XLSX file to a JSON file, focusing only on the first two columns.
    :param input_file_path: Path to the input XLSX file.
    :param output_file_path: Path to the output JSON file.
    """
    try:
        workbook = load_workbook(input_file_path)
        sheet = workbook.active

        # Extract data from the first two columns
        data = []
        for row in sheet.iter_rows(min_row=2, max_col=2, values_only=True):  # Skip header row, limit to 2 columns
            row_data = {"source": row[0], "target": row[1]}  # Map first column to 'source', second to 'target'
            data.append(row_data)

        # Write data to JSON
        with open(output_file_path, 'w', encoding='utf-8') as json_file:
            json.dump(data, json_file, indent=2, ensure_ascii=False)

        print(f"Converted {input_file_path} to {output_file_path}")
    except Exception as e:
        print(f"Error converting {input_file_path} to JSON: {e}")
        sys.exit(1)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python xlsx-to-json.py <input_xlsx_path> <output_json_path>")
        sys.exit(1)

    input_xlsx_path = sys.argv[1]
    output_json_path = sys.argv[2]

    xlsx_to_json(input_xlsx_path, output_json_path)