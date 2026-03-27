from pypdf import PdfReader
import os

pdf_path = r"C:\Users\Lenin\Documents\Development\Learning\AI\GoogleSpaAgent\UserDataSource\Reglas del negocio.pdf"

print(f"File size: {os.path.getsize(pdf_path)}")

try:
    reader = PdfReader(pdf_path)
    print(f"Number of pages: {len(reader.pages)}")
    print(f"Metadata: {reader.metadata}")
    for i, page in enumerate(reader.pages):
        text = page.extract_text()
        print(f"Page {i} text length: {len(text)}")
        if len(text) < 100:
             print(f"Page {i} raw content preview: {page.get_contents()}")
except Exception as e:
    print(f"Error reading PDF: {e}")
