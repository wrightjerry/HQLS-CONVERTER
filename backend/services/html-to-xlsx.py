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

    # Extract tables
    tables = []
    for table in soup.find_all('table'):
        table_data = []
        for row in table.find_all('tr'):
            row_data = [cell.get_text(strip=True) for cell in row.find_all(['td', 'th'])]
            table_data.append(row_data)
        tables.append(pd.DataFrame(table_data))

    # Extract custom tags
    custom_tags = {
        'name': soup.find(text=lambda text: text and 'START_NAME' in text),
        'body': soup.find(text=lambda text: text and 'START_BODY' in text),
        'title': soup.find(text=lambda text: text and 'START_TITLE' in text),
        'good_result': soup.find(text=lambda text: text and 'START_GOOD_RESULT' in text),
        'very_good_result': soup.find(text=lambda text: text and 'START_VERY_GOOD_RESULT' in text),
        'block_question': soup.find_all(text=lambda text: text and 'START_BLOCK_QUESTION' in text),
        'block_question_variants_answers': soup.find_all(text=lambda text: text and 'START_BLOCK_QUESTION_VARIANTS_ANSWERS' in text)
    }

    # Combine paragraphs, tables, and custom tags into a single DataFrame
    data = {'Paragraph': paragraphs}
    df_paragraphs = pd.DataFrame(data)
    
    # Save paragraphs and custom tags to Excel
    with pd.ExcelWriter(output_file_path, engine='openpyxl') as writer:
        df_paragraphs.to_excel(writer, sheet_name='Paragraphs', index=False)
        for i, table in enumerate(tables):
            table.to_excel(writer, sheet_name=f'Table_{i+1}', index=False)
        
        # Save custom tags to separate sheets
        for tag, content in custom_tags.items():
            if isinstance(content, list):
                content = [c.strip() for c in content]
            else:
                content = content.strip() if content else ''
            df_tag = pd.DataFrame({tag: [content]})
            df_tag.to_excel(writer, sheet_name=tag.capitalize(), index=False)

    # Print progress output
    print(f"Processed '{input_file_path}' with {len(paragraphs)} paragraphs, {len(tables)} tables, and custom tags. Saved to '{output_file_path}'")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python html-to-xlsx.py <input_html_path> <output_excel_path>")
        sys.exit(1)

    input_html_path = sys.argv[1]
    output_excel_path = sys.argv[2]

    html_to_excel(input_html_path, output_excel_path)