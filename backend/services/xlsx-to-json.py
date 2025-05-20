import os
import json
from openpyxl import load_workbook
import sys

def xlsx_to_json(input_file_path, output_file_path):
    """
    Convert an XLSX file to a JSON file, supporting multiple targets for each source.
    Each row should have the source in the first column, and one or more targets in the following columns.
    The first row (header) should contain language codes, e.g. EN, ES, FR, PT, AR.
    :param input_file_path: Path to the input XLSX file.
    :param output_file_path: Path to the output JSON file.
    """
    try:
        workbook = load_workbook(input_file_path)
        sheet = workbook.active

        # Read header row for language codes
        header = [cell for cell in next(sheet.iter_rows(min_row=1, max_row=1, values_only=True))]

        data = []
        for row in sheet.iter_rows(min_row=2, values_only=True):  # Skip header row
            source = row[0]
            if source is None or str(source).strip() == "":
                continue  # Skip rows with empty source

            source_lang = header[0] if header and header[0] else "EN"
            source_text = f"{source_lang}: {source}"

            targets = []
            for idx, cell in enumerate(row[1:], start=1):
                if cell is not None and str(cell).strip() != "":
                    lang = header[idx] if idx < len(header) and header[idx] else ""
                    if lang:
                        targets.append(f"{lang}: {cell}")
                    else:
                        targets.append(str(cell))
            data.append({"source": source_text, "targets": targets})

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