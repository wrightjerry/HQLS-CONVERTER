import os
import sys
import re
import pandas as pd
from bs4 import BeautifulSoup, NavigableString

def read_file_with_encodings(file_path, encodings=None):
    """
    Attempt to read the file using a list of encodings.
    Returns the file content as a string or None if all encodings fail.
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
    
    Returns a dictionary where keys are tag names and values are either a string
    (if one match) or a list of strings (if multiple matches).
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
            custom_tags[tag] = matches[0].strip() if len(matches) == 1 else [m.strip() for m in matches]
    return custom_tags

def extract_paragraphs(soup):
    """
    Extract paragraphs in a way that preserves sentence integrity and 
    includes any content that appears before the first <p> tag.
    
    - It first iterates over the body’s immediate children to capture text before any <p> tag.
    - Then, it adds text from each <p> tag, using a space as a separator.
    - If no <p> tags exist, it falls back to the entire body text.
    """
    paragraphs = []
    body = soup.body if soup.body else soup

    # Capture text from nodes before the first <p> tag.
    pre_text_parts = []
    for child in body.children:
        if getattr(child, 'name', None) == 'p':
            break
        if isinstance(child, NavigableString):
            text = child.strip()
            if text:
                pre_text_parts.append(text)
        else:
            text = child.get_text(" ", strip=True)
            if text:
                pre_text_parts.append(text)
    pre_text = " ".join(pre_text_parts).strip()
    if pre_text:
        paragraphs.append(pre_text)
    
    # Now capture all <p> tag texts.
    p_tags = body.find_all('p')
    if p_tags:
        for p in p_tags:
            p_text = p.get_text(" ", strip=True)
            if p_text:
                paragraphs.append(p_text)
    else:
        # Fallback: use entire body text as one paragraph.
        full_text = body.get_text(" ", strip=True)
        if full_text:
            paragraphs = [full_text]
    
    return paragraphs

def extract_tables(soup):
    """
    Extract tables from the HTML.
    Checks for a <tbody> tag; if found, it iterates over its rows, otherwise
    it uses all <tr> elements. Each cell's text is extracted using a space separator
    to maintain sentence integrity.
    
    Returns a list of Pandas DataFrames (one per table).
    """
    tables = []
    for table in soup.find_all('table'):
        table_data = []
        tbody = table.find('tbody')
        rows = tbody.find_all('tr') if tbody else table.find_all('tr')
        for row in rows:
            cells = row.find_all(['th', 'td'])
            if cells:
                row_data = [cell.get_text(" ", strip=True) for cell in cells]
                table_data.append(row_data)
        if table_data:
            tables.append(pd.DataFrame(table_data))
    return tables

def html_to_excel(input_file_path, output_file_path):
    """
    Convert an HTML file to an Excel workbook with a single sheet that 
    consolidates paragraphs, tables, and custom tag content.
    """
    # Read the file content using multiple encoding attempts.
    content = read_file_with_encodings(input_file_path)
    if content is None:
        print(f"Warning: Could not decode '{input_file_path}' with any attempted encoding. Skipping file.")
        return
    
    # Parse the HTML content.
    soup = BeautifulSoup(content, 'html.parser')
    
    # Extract paragraphs (including content before <p> tags).
    paragraphs = extract_paragraphs(soup)
    
    # Re-parse the original content to extract tables (since soup may have been modified).
    soup_for_tables = BeautifulSoup(content, 'html.parser')
    tables = extract_tables(soup_for_tables)
    
    # Extract custom tags using regex on the raw content.
    custom_tags = extract_custom_tags(content)
    
    # Combine all results into a single list of output lines.
    lines = []
    
    # Add paragraphs.
    lines.append("Paragraphs:")
    for para in paragraphs:
        lines.append(para)
    lines.append("")  # Blank row
    
    # Add tables.
    lines.append("Tables:")
    for i, table_df in enumerate(tables, start=1):
        lines.append(f"Table {i}:")
        for idx, row in table_df.iterrows():
            # Join cell contents with a separator.
            joined = " | ".join([str(cell) for cell in row])
            lines.append(joined)
        lines.append("")  # Blank row after each table
    
    # Add custom tags.
    lines.append("Custom Tags:")
    for tag, value in custom_tags.items():
        if isinstance(value, list):
            value_str = " ; ".join(value)
        else:
            value_str = value
        lines.append(f"{tag.capitalize()}: {value_str}")
    
    # Create a DataFrame from the combined output.
    combined_df = pd.DataFrame({"Combined Output": lines})
    
    # Write the DataFrame to an Excel file (single sheet).
    with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
        combined_df.to_excel(writer, sheet_name="Combined", index=False)
    
    print(f"Processed '{input_file_path}' with {len(paragraphs)} paragraphs, {len(tables)} tables, and {len(custom_tags)} custom tags. Saved to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)
    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]
    html_to_excel(input_html_path, output_excel_path)