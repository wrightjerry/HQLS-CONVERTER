import os
import pandas as pd
from bs4 import BeautifulSoup
import sys

def html_to_excel(input_file_path, output_file_path):
    # Try different encodings
    encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
    content = None

    for encoding in encodings:
        try:
            with open(input_file_path, 'r', encoding=encoding) as file:
                content = file.read()
            break  # If successful, break the loop
        except UnicodeDecodeError:
            continue

    if content is None:
        print(f"Warning: Could not decode '{input_file_path}' with any of the attempted encodings. Skipping file.")
        return

    # Read and parse the HTML file
    soup = BeautifulSoup(content, 'html.parser')

    # Extract paragraphs
    paragraphs = [p.get_text(strip=True) for p in soup.find_all('p') if p.get_text(strip=True)]

    # Create a DataFrame with paragraphs
    df = pd.DataFrame(paragraphs, columns=['Paragraph'])

    # Save DataFrame to Excel
    df.to_excel(output_file_path, index=False, engine='openpyxl')

    # Print progress output
    print(f"Processed '{input_file_path}' with {len(paragraphs)} paragraphs. Saved to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)

    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    html_to_excel(input_html_path, output_excel_path)