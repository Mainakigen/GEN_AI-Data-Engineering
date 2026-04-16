import fitz
import pytesseract
from PIL import Image

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

files = [
    r"C:\Users\Laptop\Documents\Eden care\Sharma Siddharth Claim Form.pdf",
    r"C:\Users\Laptop\Documents\Eden care\Deepak Bodkhe Claim Form.pdf",
    r"C:\Users\Laptop\Documents\Eden care\claim form Wanjiku Kamua.pdf",
]

for f in files:
    print(f"=== {f.split(chr(92))[-1]} ===")
    doc = fitz.open(f)
    for i, page in enumerate(doc):
        zoom = 2.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        text = pytesseract.image_to_string(img)
        print(text)
        print("---")
    doc.close()
    print()
