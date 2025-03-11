##############################################################
# SCRIPT TO EXTRACT TRANSLATIONS FROM .PO FILES AND SAVE TO XLSX
##############################################################

import os
from polib import pofile
import pandas as pd
import sys

def process_po_file(input_file_path, output_file_path):
    """
    Processes a .po file, extracts translations, and saves them to an Excel file.
    :param input_file_path: Path to the .po file.
    :param output_file_path: Path to the output .xlsx file.
    """
    try:
        # Load the .po file
        po = pofile(input_file_path)
        data = []

        # Extract msgid (original text) and msgstr (translated text) pairs
        for entry in po:
            if entry.msgid and entry.msgstr:  # Ensure both fields are present
                data.append({"msgid": entry.msgid, "msgstr": entry.msgstr})

        # Convert extracted data to a DataFrame and save to Excel
        if data:
            df = pd.DataFrame(data)
            df.to_excel(output_file_path, index=False)
            print(f"Text from {input_file_path} has been saved to {output_file_path}.")
        else:
            print(f"No valid translations found in {input_file_path}.")
    except SyntaxError as e:
        print(f"Syntax error in {input_file_path}: {e}")
    except ValueError as e:
        print(f"Value error in {input_file_path}: {e}")
    except Exception as e:
        print(f"Unexpected error processing {input_file_path}: {e}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python po-to-xlsx.py <input_po_path> <output_excel_path>")
        sys.exit(1)

    input_po_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    process_po_file(input_po_path, output_excel_path)