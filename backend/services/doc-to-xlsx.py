import os
import sys
from docx import Document  # Library to handle .docx files
from openpyxl import Workbook  # Library to create and edit Excel files
from tika import parser  # Tika for extracting text from .doc files


def clean_text(paragraph):
    """Extract plain text from a paragraph, ignoring any formatting."""
    return paragraph.text.strip()  # Remove leading and trailing spaces


def write_paragraph_to_excel(sheet, text, row):
    """Write paragraph text to an Excel sheet."""
    if text:  # Only write non-empty paragraphs
        sheet.cell(row=row, column=1).value = text  # Write text to the first column
        return row + 1  # Move to the next row
    return row  # Return the same row if no text is written


def write_table_to_excel(sheet, table, start_row):
    """Write table data from a .docx file into an Excel sheet."""
    row = start_row  # Start writing from the given row
    for tbl_row in table.rows:  # Iterate through table rows
        col = 1  # Initialize column index
        for cell in tbl_row.cells:  # Iterate through table cells
            sheet.cell(row=row, column=col).value = clean_text(cell)  # Write cleaned text to Excel
            col += 1  # Move to the next column
        row += 1  # Move to the next row after processing a table row
    return row  # Return the updated row index


def extract_text_from_doc(doc_path):
    """Extract plain text from a .doc file using Apache Tika."""
    parsed = parser.from_file(doc_path)  # Use Tika to parse the file
    return parsed["content"] if parsed and "content" in parsed else ""  # Return extracted text


def docx_to_excel(input_docx_path, excel_path):
    print(f"Converting {input_docx_path} to {excel_path}")
    """Convert a .docx file into an Excel file."""
    doc = Document(input_docx_path)  # Load the .docx file

    # Create a new Excel workbook and select the active worksheet
    workbook = Workbook()
    sheet = workbook.active

    # Initialize row counter for Excel
    row = 1
    table_count = 0  # Keep track of tables encountered

    # Iterate over the document's elements: paragraphs and tables
    for element in doc.element.body:
        if element.tag.endswith('p'):  # Check if element is a paragraph
            paragraph = element
            text = clean_text(paragraph)  # Extract text
            row = write_paragraph_to_excel(sheet, text, row)  # Write to Excel
        elif element.tag.endswith('tbl'):  # Check if element is a table
            table = doc.tables[table_count]  # Get the corresponding table object
            row = write_table_to_excel(sheet, table, row)  # Write table data to Excel
            table_count += 1  # Move to the next table

    # Save the Excel file
    workbook.save(excel_path)
    print(f'Text from {input_docx_path} has been saved to {excel_path}.')


def text_to_excel(text, excel_path):
    """Save extracted plain text (from a .doc file) to an Excel file."""
    workbook = Workbook()
    sheet = workbook.active

    row = 1  # Start writing from the first row
    for line in text.splitlines():  # Split text into lines
        line = line.strip()  # Remove unnecessary spaces
        if line:  # Write non-empty lines to Excel
            sheet.cell(row=row, column=1).value = line
            row += 1  # Move to the next row

    workbook.save(excel_path)  # Save the Excel file
    print(f'Text has been saved to {excel_path}.')


def process_folder(input_folder, output_folder):
    """Process all .doc and .docx files in a given folder and save extracted content to Excel."""
    os.makedirs(output_folder, exist_ok=True)  # Create output folder if it doesn't exist
    print(f"Searching for .doc and .docx files in: {input_folder}")

    for filename in os.listdir(input_folder):  # Loop through files in the folder
        if filename.endswith('.docx') or filename.endswith('.doc'):  # Process only .doc and .docx files
            input_path = os.path.join(input_folder, filename)  # Full path of the input file
            output_excel_path = os.path.join(output_folder, f"{os.path.splitext(filename)[0]}.xlsx")  # Output Excel path

            try:
                if filename.endswith('.docx'):  # If it's a .docx file
                    print(f"Processing .docx file: {filename}")
                    docx_to_excel(input_path, output_excel_path)  # Extract text and tables from .docx
                elif filename.endswith('.doc'):  # If it's a .doc file
                    print(f"Processing .doc file: {filename}")
                    text = extract_text_from_doc(input_path)  # Extract plain text using Tika
                    text_to_excel(text, output_excel_path)  # Save extracted text to Excel
            except Exception as e:
                print(f"Error processing {input_path}: {e}")  # Handle errors gracefully


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python doc-to-xlsx.py <input_path> <output_path>")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2]

    if input_path.endswith('.docx'):
        docx_to_excel(input_path, output_path)
    elif input_path.endswith('.doc'):
        text = extract_text_from_doc(input_path)
        text_to_excel(text, output_path)
    else:
        print("Unsupported file format. Please provide a .doc or .docx file.")
        sys.exit(1)