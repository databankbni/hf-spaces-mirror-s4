import zipfile
import xml.etree.ElementTree as ET
import sys

def extract_text_from_docx(docx_path):
    try:
        with zipfile.ZipFile(docx_path) as docx:
            xml_content = docx.read('word/document.xml')
            tree = ET.fromstring(xml_content)
            
            # The namespace for Word XML
            namespace = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
            
            # Extract all text nodes
            paragraphs = []
            for paragraph in tree.findall('.//w:p', namespace):
                texts = [node.text for node in paragraph.findall('.//w:t', namespace) if node.text]
                if texts:
                    paragraphs.append(''.join(texts))
            
            with open('feedback.txt', 'w', encoding='utf-8') as f:
                f.write('\n'.join(paragraphs))
            print("Successfully written to feedback.txt")
    except Exception as e:
        print(f"Error reading docx: {e}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        extract_text_from_docx(sys.argv[1])
    else:
        print("Please provide a docx file path.")
