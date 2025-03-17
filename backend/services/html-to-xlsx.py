import os
import sys
import pandas as pd
from bs4 import BeautifulSoup, NavigableString

def read_file_with_encodings(file_path, encodings=None):
    """
    Attempts to read a file using several encodings.
    Returns the file content as a string, or None if all fail.
    """
    if encodings is None:
        encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    return None

def extract_ordered_content(element):
    """
    Recursively extracts text content from the HTML element in the order it appears.
    
    - If the element is a table, it processes its rows (including those inside <tbody>) 
      and returns each row as a single string (cells separated by " | ").
    - If the element is block-level (p, div, li), it returns its full text as one block.
    - Otherwise, if it’s a NavigableString, returns its stripped text.
    - For other elements, it recurses over their children.
    
    This approach avoids duplicating content and returns each text block only once.
    """
    # Process tables specially.
    if element.name == 'table':
        rows = []
        tbody = element.find('tbody')
        table_rows = tbody.find_all('tr') if tbody else element.find_all('tr')
        for row in table_rows:
            cells = row.find_all(['th', 'td'])
            if cells:
                row_text = " | ".join(cell.get_text(" ", strip=True) for cell in cells)
                rows.append(row_text)
        return rows

    # For block-level containers, return their complete text.
    if element.name in ['p', 'div', 'li']:
        text = element.get_text(" ", strip=True)
        return [text] if text else []

    # If the element is a NavigableString, return its text.
    if isinstance(element, NavigableString):
        text = element.strip()
        return [text] if text else []

    # Otherwise, recurse over children.
    content = []
    for child in element.children:
        child_content = extract_ordered_content(child)
        if child_content:
            content.extend(child_content)
    return content

def html_to_excel(input_file_path, output_file_path):
    """
    Reads an HTML file and writes its content to a single Excel sheet.
    The output reflects the natural order of the HTML (including table rows),
    without duplicating or scattering text.
    """
    content = read_file_with_encodings(input_file_path)
    if content is None:
        print(f"Warning: Could not decode '{input_file_path}'.")
        return

    soup = BeautifulSoup(content, 'html.parser')
    # Use the <body> if available; otherwise, the whole document.
    container = soup.body if soup.body else soup

    # Extract content in order from the DOM.
    ordered_lines = extract_ordered_content(container)
    # Remove empty lines.
    ordered_lines = [line for line in ordered_lines if line.strip()]

    df = pd.DataFrame({"Content": ordered_lines})
    with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name="Sheet1", index=False)
    print(f"Processed '{input_file_path}' and saved content to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)
    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]
    html_to_excel(input_html_path, output_excel_path)