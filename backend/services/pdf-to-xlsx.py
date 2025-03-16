import os
import openpyxl
from openpyxl import Workbook
import fitz  # PyMuPDF
import sys

def extract_sentences_from_pdf(pdf_file):
    """
    Extracts all sentences from a PDF file, splitting on periods.
    """
    try:
        document = fitz.open(pdf_file)
    except Exception as e:
        print(f"Error opening PDF file: {e}")
        return []

    sentences = []

    # Iterate through each page in the PDF
    for page_num in range(len(document)):
        try:
            page = document.load_page(page_num)
            text = page.get_text("text")
        except Exception as e:
            print(f"Error reading page {page_num}: {e}")
            continue

        # Split text into sentences using periods as delimiters
        page_sentences = text.replace("\n", " ").split(".")
        # Remove leading/trailing whitespace and ignore empty sentences
        sentences.extend([sentence.strip() for sentence in page_sentences if sentence.strip()])

    return sentences

def write_sentences_to_excel(sentences, output_file):
    """
    Writes sentences to an Excel file, each sentence in a new row.
    """
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Extracted Sentences"

    # Write each sentence to a row
    for index, sentence in enumerate(sentences, start=1):
        sheet.cell(row=index, column=1, value=sentence)

    # Save the Excel workbook
    workbook.save(output_file)

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python pdf-to-xlsx.py <input_pdf_path> <output_excel_path>")
        sys.exit(1)

    pdf_path = sys.argv[1]
    excel_path = sys.argv[2]

    # Extract sentences from the PDF
    sentences = extract_sentences_from_pdf(pdf_path)

    if sentences:
        # Save the sentences to an Excel file
        write_sentences_to_excel(sentences, excel_path)
        print(f"Sentences have been extracted and saved to {excel_path}")
    else:
        print("No sentences were extracted from the PDF.")