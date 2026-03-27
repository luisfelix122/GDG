import os
from pypdf import PdfReader

# Adjust path if needed, assuming user root is C:\Users\Lenin
# The user mentioned C:\Users\Lenin\Documents\Development\Learning\AI\GoogleSpaAgent\UserDataSource\Reglas del negocio.pdf
pdf_path = r"C:\Users\Lenin\Documents\Development\Learning\AI\GoogleSpaAgent\UserDataSource\Reglas del negocio.pdf"

if not os.path.exists(pdf_path):
    print(f"File not found: {pdf_path}")
else:
    try:
        reader = PdfReader(pdf_path)
        print(f"--- Number of Pages: {len(reader.pages)} ---")
        full_text = ""
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            full_text += f"\n--- Page {i+1} ---\n{text}\n"
            
        with open("pdf_rules_extracted.txt", "w", encoding="utf-8") as f:
            f.write(full_text)
        print("Extraction complete. Written to pdf_rules_extracted.txt")

    except Exception as e:
        print(f"Error reading PDF: {e}")
        import traceback
        traceback.print_exc()
