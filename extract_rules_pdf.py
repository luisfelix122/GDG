from pypdf import PdfReader
import os

pdf_path = r"C:\Users\Lenin\Documents\Development\Learning\AI\GoogleSpaAgent\UserDataSource\Reglas del negocio.pdf"

try:
    reader = PdfReader(pdf_path)
    text = ""
    for page in reader.pages:
        text += page.extract_text() + "\n"
    print(text)
except Exception as e:
    print(f"Error reading PDF: {e}")
