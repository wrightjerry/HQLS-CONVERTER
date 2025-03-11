##############################################################
# SCRIPT TO PROCESS EXCEL FILES: REMOVE IMAGES & FORMAT CELLS
##############################################################

import zipfile
import os
import shutil
from openpyxl import load_workbook, Workbook
from openpyxl.styles import Border, Side, Font
from openpyxl.utils import get_column_letter
from copy import copy
import xlrd
import sys

def convert_xls_to_xlsx(xls_path, xlsx_path):
    """
    Convert an .xls file to .xlsx format.
    """
    try:
        workbook = xlrd.open_workbook(xls_path)
        new_workbook = Workbook()
        
        for sheet_index in range(workbook.nsheets):
            xls_sheet = workbook.sheet_by_index(sheet_index)
            if sheet_index == 0:
                new_sheet = new_workbook.active
            else:
                new_sheet = new_workbook.create_sheet(title=xls_sheet.name)
            
            for row_index in range(xls_sheet.nrows):
                for col_index in range(xls_sheet.ncols):
                    new_sheet.cell(row=row_index + 1, column=col_index + 1).value = xls_sheet.cell_value(row_index, col_index)
        
        new_workbook.save(xlsx_path)
        print(f"Converted {xls_path} to {xlsx_path}")
        return xlsx_path
    except Exception as e:
        raise RuntimeError(f"Failed to convert {xls_path} to .xlsx: {e}")

def process_excel_file(input_file_path, output_file_path):
    try:
        # Convert .xls files to .xlsx if necessary
        if input_file_path.lower().endswith('.xls'):
            xlsx_file_path = input_file_path.rsplit('.', 1)[0] + '.xlsx'
            input_file_path = convert_xls_to_xlsx(input_file_path, xlsx_file_path)

        print(f"Processing file: {input_file_path}")

        # Load the workbook
        wb = load_workbook(input_file_path)

        # Iterate through all sheets
        for sheet_name in wb.sheetnames:
            sheet = wb[sheet_name]

            # 1. Delete column D (4th column)
            sheet.delete_cols(4)

            # 2. Assign borders to all cells
            thin_border = Border(left=Side(style='thin'),
                                 right=Side(style='thin'),
                                 top=Side(style='thin'),
                                 bottom=Side(style='thin'))

            for row in sheet.iter_rows():
                for cell in row:
                    try:
                        cell.border = thin_border
                    except Exception as e:
                        raise RuntimeError(f"Error setting border for cell {cell.coordinate} in sheet '{sheet_name}': {e}")

            # 3. Change text size to 14
            font_size_14 = Font(size=14)
            for row in sheet.iter_rows():
                for cell in row:
                    try:
                        cell.font = font_size_14
                    except Exception as e:
                        raise RuntimeError(f"Error setting font for cell {cell.coordinate} in sheet '{sheet_name}': {e}")

            # 6. Wrap text in all cells
            for row in sheet.iter_rows():
                for cell in row:
                    try:
                        alignment = copy(cell.alignment)
                        alignment.wrap_text = True
                        cell.alignment = alignment
                    except Exception as e:
                        raise RuntimeError(f"Error setting alignment for cell {cell.coordinate} in sheet '{sheet_name}': {e}")

            # Clear image blocks if any
            if hasattr(sheet, "_images") and sheet._images:
                sheet._images.clear()

        # Save the workbook without image blocks to a temporary file
        temp_file_path = os.path.join(os.path.dirname(output_file_path), "temp_no_images.xlsx")
        wb.save(temp_file_path)

        # Create a temporary directory to work with
        temp_dir = os.path.join(os.path.dirname(output_file_path), "temp_xlsx")
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
        os.mkdir(temp_dir)

        # Unzip the .xlsx file with removed image blocks into the temp directory
        with zipfile.ZipFile(temp_file_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)

        # Locate and delete image files from the xl/media directory
        media_path = os.path.join(temp_dir, 'xl', 'media')
        if os.path.exists(media_path):
            for image_file in os.listdir(media_path):
                img_path = os.path.join(media_path, image_file)
                os.remove(img_path)
                print(f"Removed image: {image_file}")
        else:
            print("No images found in the file.")

        # Repack the cleaned content into the new .xlsx file
        with zipfile.ZipFile(output_file_path, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as zip_out:
            for root, dirs, files in os.walk(temp_dir):
                for file in files:
                    abs_path = os.path.join(root, file)
                    arc_name = os.path.relpath(abs_path, temp_dir)
                    zip_out.write(abs_path, arc_name)

        # Clean up temporary files and directories
        os.remove(temp_file_path)
        shutil.rmtree(temp_dir)
        print(f"File processed and saved to: {output_file_path}")

    except Exception as e:
        raise RuntimeError(f"Error processing file '{input_file_path}': {e}")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python xls-to-xlsx.py <input_xls_path> <output_xlsx_path>")
        sys.exit(1)

    input_xls_path = sys.argv[1]
    output_xlsx_path = sys.argv[2]

    process_excel_file(input_xls_path, output_xlsx_path)