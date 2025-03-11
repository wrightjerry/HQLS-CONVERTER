import os
import openpyxl
from openpyxl import Workbook
from PyPDF2 import PdfReader
import sys

def extract_sentences_from_pdf(pdf_file):
    """
    Extracts all sentences from a PDF file, splitting on periods.
    """
    reader = PdfReader(pdf_file)
    sentences = []

    # Iterate through each page in the PDF
    for page in reader.pages:
        # Extract text from the page
        text = page.extract_text()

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

    # Save the sentences to an Excel file
    write_sentences_to_excel(sentences, excel_path)

    print(f"Sentences have been extracted and saved to {excel_path}")