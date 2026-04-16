import pdfplumber

files = [
    r"C:\Users\Laptop\Documents\Eden care\Sharma Siddharth Claim Form.pdf",
    r"C:\Users\Laptop\Documents\Eden care\Deepak Bodkhe Claim Form.pdf",
    r"C:\Users\Laptop\Documents\Eden care\claim form Wanjiku Kamua.pdf",
]

for f in files:
    print(f"=== {f.split(chr(92))[-1]} ===")
    with pdfplumber.open(f) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text()
            if text:
                print(text)
                print("---")
    print()
