##############################################################
# SCRIPT TO EXTRACT TRANSLATIONS FROM TMX FILES AND SAVE TO XLSX
##############################################################

import os
from lxml import etree as ET
from openpyxl import Workbook
import sys

def validate_tmx_file(tmx_path):
    """
    Validate the TMX file to ensure it is well-formed.
    """
    try:
        parser = ET.XMLParser(encoding="utf-8", recover=True)  # Enables error recovery
        ET.parse(tmx_path, parser=parser)
        return True
    except ET.XMLSyntaxError as e:
        print(f"Invalid TMX file: {tmx_path}. Error: {e}")
        return False

def extract_tmx_data(tmx_path):
    """
    Extract translation data from a .tmx file.
    Returns a list of tuples (source_text, target_text).
    """
    if not validate_tmx_file(tmx_path):
        raise ValueError(f"Invalid TMX file: {tmx_path}")

    try:
        parser = ET.XMLParser(encoding="utf-8", recover=True)
        tree = ET.parse(tmx_path, parser=parser)
        root = tree.getroot()

        if root is None:
            raise ValueError(f"Invalid TMX file structure: {tmx_path}")

        # Detect namespaces dynamically to handle TMX variations
        namespaces = root.nsmap if root.nsmap else {}

        # Locate the <body> element containing translation units
        body = root.find('.//body', namespaces)
        if body is None:
            raise ValueError(f"No <body> element found in TMX file: {tmx_path}")

        translations = []
        for tu in body.findall('tu', namespaces):  # Iterate through translation units
            source_text, target_text = None, None

            for tuv in tu.findall('tuv', namespaces):  # Iterate through translation variants
                lang = tuv.get('{http://www.w3.org/XML/1998/namespace}lang')
                text = tuv.find('seg', namespaces).text if tuv.find('seg', namespaces) is not None else ''

                # Identify source and target language segments
                if lang and lang.startswith('en'):  # Assuming 'en' as source language
                    source_text = text
                elif lang:  # Any other language as target
                    target_text = text

            if source_text or target_text:
                translations.append((source_text, target_text))

        return translations

    except Exception as e:
        print(f"Skipping invalid TMX file {tmx_path}: {e}")
        return []

def write_to_excel(data, excel_path):
    """
    Write extracted translation data to an Excel (.xlsx) file.
    Each row in the spreadsheet contains source_text and target_text.
    """
    workbook = Workbook()
    sheet = workbook.active

    # Define column headers
    sheet.cell(row=1, column=1).value = "Source Text"
    sheet.cell(row=1, column=2).value = "Target Text"

    # Populate Excel sheet with translation data
    row = 2
    for source_text, target_text in data:
        sheet.cell(row=row, column=1).value = source_text
        sheet.cell(row=row, column=2).value = target_text
        row += 1

    workbook.save(excel_path)
    print(f"Data saved to {excel_path}.")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python tmx-to-xlsx.py <input_tmx_path> <output_excel_path>")
        sys.exit(1)

    input_tmx_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    try:
        data = extract_tmx_data(input_tmx_path)
        write_to_excel(data, output_excel_path)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)