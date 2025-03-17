import os
import sys
import re
import pandas as pd
from bs4 import BeautifulSoup, NavigableString

def read_file_with_encodings(file_path, encodings=None):
    """
    Attempts to read a file using several encodings.
    Returns the file content as a string or None if all fail.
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

def extract_custom_tags(text):
    """
    Extract custom tags from the raw text using regex.
    (Markers like ::: START_NAME ::: ... ::: END_NAME ::: are captured.)
    Returns a dictionary mapping tag names to their extracted text.
    """
    patterns = {
        'name': r'::: START_NAME :::(.*?)::: END_NAME :::',
        'body': r'::: START_BODY :::(.*?)::: END_BODY :::',
        'title': r'::: START_TITLE :::(.*?)::: END_TITLE :::',
        'good_result': r'::: START_GOOD_RESULT :::(.*?)::: END_GOOD_RESULT :::',
        'very_good_result': r'::: START_VERY_GOOD_RESULT :::(.*?)::: END_VERY_GOOD_RESULT :::',
        'block_question': r'::: START_BLOCK_QUESTION :::(.*?)::: END_BLOCK_QUESTION :::',
        'block_question_variants_answers': r'::: START_BLOCK_QUESTION_VARIANTS_ANSWERS :::(.*?)::: END_BLOCK_QUESTION_VARIANTS_ANSWERS :::'
    }
    custom_tags = {}
    for tag, pattern in patterns.items():
        matches = re.findall(pattern, text, flags=re.DOTALL)
        if matches:
            # If one match, store as string; if multiple, join them with " ; ".
            custom_tags[tag] = matches[0].strip() if len(matches) == 1 else " ; ".join(m.strip() for m in matches)
    return custom_tags

def extract_ordered_content(element):
    """
    Recursively traverse the element’s children (in order) and extract text blocks.
    - If the element is a <table>, it extracts each row as a line (cells joined by " | ").
    - If the element is a <p> or <div> or other container, it recursively extracts its content.
    - Navigable strings are stripped and returned if non-empty.
    Returns a list of text lines in the order they appear.
    """
    blocks = []
    # If the element is a NavigableString, return its stripped text (if not empty)
    if isinstance(element, NavigableString):
        text = element.strip()
        if text:
            return [text]
        else:
            return []
    # If the element is a table, process its rows.
    if element.name == 'table':
        # If there is a <tbody>, use it; otherwise use all <tr>
        tbody = element.find('tbody')
        rows = tbody.find_all('tr') if tbody else element.find_all('tr')
        for row in rows:
            cells = row.find_all(['th', 'td'])
            if cells:
                row_line = " | ".join(cell.get_text(" ", strip=True) for cell in cells)
                blocks.append(row_line)
        return blocks
    # For other elements, process children in order.
    for child in element.children:
        # For <br> tags, add a newline marker (optional)
        if child.name == 'br':
            blocks.append("\n")
        else:
            child_blocks = extract_ordered_content(child)
            if child_blocks:
                # For block-level elements like <p>, <div>, or <li>,
                # we join the content into one block.
                if child.name in ['p', 'div', 'li']:
                    joined = " ".join(child_blocks).strip()
                    if joined:
                        blocks.append(joined)
                else:
                    blocks.extend(child_blocks)
    return blocks

def html_to_excel(input_file_path, output_file_path):
    """
    Reads an HTML file and writes its content to a single Excel sheet.
    The output is produced in the same order as in the HTML:
      - Text nodes and container text (from paragraphs, divs, etc.)
      - Tables are rendered as rows with cells separated by " | "
      - Custom tag content (if not already part of the normal HTML structure)
        is appended at the end in order.
    """
    content = read_file_with_encodings(input_file_path)
    if content is None:
        print(f"Warning: Could not decode '{input_file_path}' with any attempted encoding. Skipping file.")
        return

    soup = BeautifulSoup(content, 'html.parser')
    
    # Choose the body if available; otherwise, use the whole document.
    container = soup.body if soup.body else soup

    # Extract the ordered content from the HTML structure.
    ordered_lines = extract_ordered_content(container)
    
    # Also extract custom tags from the raw text.
    custom_tags = extract_custom_tags(content)
    # Append custom tag content at the end in the order of appearance in the raw text.
    if custom_tags:
        for tag, value in custom_tags.items():
            # Insert the custom tag value (the tag markers are not reprinted)
            if value:
                ordered_lines.append(value)
    
    # Create a DataFrame where each line is a row.
    df = pd.DataFrame({"Content": ordered_lines})
    
    with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name="Sheet1", index=False)
    
    print(f"Processed '{input_file_path}' and saved ordered content to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)
    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]
    html_to_excel(input_html_path, output_excel_path)