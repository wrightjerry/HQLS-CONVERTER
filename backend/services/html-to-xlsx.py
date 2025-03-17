import os
import sys
import re
import pandas as pd
from bs4 import BeautifulSoup

def read_file_with_encodings(file_path, encodings=None):
    """
    Attempt to read a file using a list of encodings.
    
    Returns the file content as a string or None if no encoding worked.
    """
    if encodings is None:
        encodings = ['utf-8', 'latin-1', 'cp1252', 'iso-8859-1']
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as file:
                return file.read()
        except UnicodeDecodeError:
            continue
    return None

def extract_custom_tags(text):
    """
    Extract custom tags using regex patterns.
    
    Supported tags:
      - name, body, title, good_result, very_good_result,
        block_question, block_question_variants_answers
    Returns a dictionary where keys are tag names and values are either a string (if one match)
    or a list of strings (if multiple matches) with the tag content.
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
            # If only one match is found, store as a string; otherwise, store as a list.
            custom_tags[tag] = matches[0].strip() if len(matches) == 1 else [match.strip() for match in matches]
    return custom_tags

def extract_paragraphs(soup):
    """
    Extract paragraphs from a BeautifulSoup object.
    
    If no <p> tags are found, the function falls back to splitting the entire text
    by newline characters.
    """
    paragraphs = [p.get_text(strip=True) for p in soup.find_all('p') if p.get_text(strip=True)]
    if not paragraphs:
        # Fallback: split by newline if no <p> tags were found.
        text = soup.get_text(separator='\n')
        paragraphs = [line.strip() for line in text.split('\n') if line.strip()]
    return paragraphs

def extract_tables(soup):
    """
    Extract HTML tables from a BeautifulSoup object.
    
    Each table is converted to a Pandas DataFrame and collected into a list.
    """
    tables = []
    for table in soup.find_all('table'):
        table_data = []
        for row in table.find_all('tr'):
            row_data = [cell.get_text(strip=True) for cell in row.find_all(['td', 'th'])]
            table_data.append(row_data)
        if table_data:
            tables.append(pd.DataFrame(table_data))
    return tables

def extract_body_content(soup):
    """
    Extract all content within the body tag, including content before <p> tags.
    """
    body_content = soup.body.get_text(separator='\n', strip=True)
    return [line.strip() for line in body_content.split('\n') if line.strip()]

def html_to_excel(input_file_path, output_file_path):
    """
    Convert an HTML file to an Excel workbook.
    
    The script extracts paragraphs, tables, and custom tag content
    and saves them into separate sheets.
    """
    # Read the file content with multiple encoding attempts.
    content = read_file_with_encodings(input_file_path)
    if content is None:
        print(f"Warning: Could not decode '{input_file_path}' with the attempted encodings. Skipping file.")
        return

    # Parse HTML content with BeautifulSoup.
    soup = BeautifulSoup(content, 'html.parser')

    # Extract paragraphs, tables, and body content.
    paragraphs = extract_paragraphs(soup)
    tables = extract_tables(soup)
    body_content = extract_body_content(soup)

    # Extract custom tags using regex directly on the raw content.
    custom_tags = extract_custom_tags(content)

    # Create DataFrames for paragraphs and body content.
    df_paragraphs = pd.DataFrame({'Paragraph': paragraphs}) if paragraphs else pd.DataFrame({'Message': ['No paragraphs found']})
    df_body_content = pd.DataFrame({'Body Content': body_content}) if body_content else pd.DataFrame({'Message': ['No body content found']})

    # Write the extracted data to an Excel file.
    with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
        df_paragraphs.to_excel(writer, sheet_name='Paragraphs', index=False)
        df_body_content.to_excel(writer, sheet_name='Body Content', index=False)
        
        # Save each table to its own sheet.
        for i, table_df in enumerate(tables, start=1):
            table_df.to_excel(writer, sheet_name=f'Table_{i}', index=False)
        
        # Save each custom tag to a separate sheet.
        for tag, tag_content in custom_tags.items():
            if isinstance(tag_content, list):
                df_tag = pd.DataFrame({tag: tag_content})
            else:
                df_tag = pd.DataFrame({tag: [tag_content]})
            # Ensure sheet names are within Excel's character limits.
            sheet_name = tag.capitalize()[:31]
            df_tag.to_excel(writer, sheet_name=sheet_name, index=False)

    # Print a progress message.
    print(f"Processed '{input_file_path}' with {len(paragraphs)} paragraphs, {len(tables)} tables, and {len(custom_tags)} custom tags. Saved to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)

    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    html_to_excel(input_html_path, output_excel_path)