import os
import sys
import re
import pandas as pd
from bs4 import BeautifulSoup

def read_file_with_encodings(file_path, encodings=None):
    """
    Attempt to read the file using a list of encodings.
    Returns the file content as a string, or None if all encodings fail.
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
    Extract custom tags using regex patterns.
    Supported tags: name, body, title, good_result, very_good_result,
    block_question, block_question_variants_answers.
    Returns a dictionary where keys are tag names and values are either a string (if one match)
    or a list of strings (if multiple matches).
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
            # If only one match, store as a string; otherwise, as a list.
            custom_tags[tag] = matches[0].strip() if len(matches) == 1 else [m.strip() for m in matches]
    return custom_tags

def extract_paragraphs(soup):
    """
    Extracts all text from the HTML (excluding scripts, styles, and tables)
    so that content before any <p> tags is captured.
    """
    # Remove scripts, styles, etc.
    for tag in soup(['script', 'style']):
        tag.decompose()
    # Remove tables to avoid duplicating their text in the paragraph output.
    for table in soup.find_all('table'):
        table.decompose()
    text = soup.get_text(separator="\n", strip=True)
    paragraphs = [line for line in text.split("\n") if line]
    return paragraphs

def extract_tables(soup):
    """
    Extracts tables from the HTML.
    Checks for a <tbody> in each table; if found, uses its rows, otherwise uses all <tr> elements.
    Returns a list of DataFrames (one per table).
    """
    tables = []
    for table in soup.find_all('table'):
        table_data = []
        tbody = table.find('tbody')
        rows = tbody.find_all('tr') if tbody else table.find_all('tr')
        for row in rows:
            cells = row.find_all(['th', 'td'])
            if cells:
                row_data = [cell.get_text(strip=True) for cell in cells]
                table_data.append(row_data)
        if table_data:
            tables.append(pd.DataFrame(table_data))
    return tables

def html_to_excel(input_file_path, output_file_path):
    """
    Converts an HTML file to an Excel workbook.
    Extracts body text (as paragraphs), tables, and custom-tag content,
    saving each to separate sheets in the Excel file.
    """
    # Read file content using multiple encodings.
    content = read_file_with_encodings(input_file_path)
    if content is None:
        print(f"Warning: Could not decode '{input_file_path}' with any attempted encoding. Skipping file.")
        return

    # Parse the HTML content.
    soup = BeautifulSoup(content, 'html.parser')
    
    # Extract paragraphs from the entire document.
    paragraphs = extract_paragraphs(soup)
    
    # Re-parse the original content to extract tables (since tables were removed for paragraphs).
    soup_for_tables = BeautifulSoup(content, 'html.parser')
    tables = extract_tables(soup_for_tables)
    
    # Extract custom tags from the raw content.
    custom_tags = extract_custom_tags(content)

    df_paragraphs = pd.DataFrame({'Paragraph': paragraphs}) if paragraphs else pd.DataFrame({'Message': ['No paragraphs found']})
    
    with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
        # Write paragraphs to the "Paragraphs" sheet.
        df_paragraphs.to_excel(writer, sheet_name='Paragraphs', index=False)
        
        # Write each table to its own sheet.
        for i, table_df in enumerate(tables, start=1):
            table_df.to_excel(writer, sheet_name=f'Table_{i}', index=False)
        
        # Write custom tag content to separate sheets.
        for tag, tag_content in custom_tags.items():
            if isinstance(tag_content, list):
                df_tag = pd.DataFrame({tag: tag_content})
            else:
                df_tag = pd.DataFrame({tag: [tag_content]})
            # Excel sheet names are limited to 31 characters.
            sheet_name = tag.capitalize()[:31]
            df_tag.to_excel(writer, sheet_name=sheet_name, index=False)
    
    print(f"Processed '{input_file_path}' with {len(paragraphs)} paragraphs, {len(tables)} tables, and {len(custom_tags)} custom tags. Saved to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)
    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]
    html_to_excel(input_html_path, output_excel_path)