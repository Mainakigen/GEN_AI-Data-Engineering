import fitz
import pytesseract
from PIL import Image
import pandas as pd
import re
import os
import json

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

INVOICE_FILES = [
    r"C:\Users\Laptop\Documents\Eden care\Nairobi_Lifecare_Hospital_Invoice_Wanjiku_Kamau.pdf",
    r"C:\Users\Laptop\Documents\Eden care\Nairobi_Lifecare_Hospital_Invoice_Deepak_Bodkhe.pdf",
    r"C:\Users\Laptop\Documents\Eden care\Nairobi_Lifecare_Hospital_Invoice_Sharma_Siddharth.pdf",
]

OUTPUT_FILE = r"C:\Users\Laptop\Documents\Eden care\invoice_data_v2.csv"
OUTPUT_JSON = r"C:\Users\Laptop\Documents\Eden care\invoice_data_v2.json"


def extract_text_with_fitz(pdf_path):
    doc = fitz.open(pdf_path)
    page = doc[0]
    text = page.get_text()
    doc.close()
    return text


def extract_with_ocr(pdf_path):
    doc = fitz.open(pdf_path)
    page = doc[0]
    zoom = 2.5
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat)
    img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
    custom_config = r"--oem 3 --psm 4"
    text = pytesseract.image_to_string(img, config=custom_config)
    doc.close()
    return text


def extract_invoice_data(pdf_path):
    text_fitz = extract_text_with_fitz(pdf_path)
    text_ocr = extract_with_ocr(pdf_path)
    full_text = text_fitz + "\n" + text_ocr

    data = {
        "Source_File": os.path.basename(pdf_path),
        "Invoice_Number": "",
        "Patient_Name": "",
        "Membership_Number": "",
        "Hospital_No": "",
        "Visit_Type": "",
        "Phone": "",
        "Date_of_Visit": "",
        "Healthcare_Facility": "Nairobi Lifecare Hospital",
        "Service_Description": "",
        "Total_Amount": 0,
    }

    patterns = {
        "Invoice_Number": r"Invoice No:\s*([A-Z0-9-]+)",
        "Patient_Name": r"Full Name:\s*\n?([A-Za-z]+(?:\s+[A-Za-z]+)+)",
        "Membership_Number": r"Member No:\s*\n?(\d+)",
        "Hospital_No": r"Hospital No:\s*\n?(\d+)",
        "Visit_Type": r"Visit Type:\s*\n?(\w+)",
        "Phone": r"Phone:\s*\n?([\d+-]+)",
        "Date_of_Visit": r"Date:\s*\n?(\d{1,2}\s+\w+\s+\d{4})",
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, full_text, re.IGNORECASE)
        if match:
            data[key] = match.group(1).strip()

    data["Patient_Name"] = data.get("Patient_Name", "").split("\n")[0].strip()
    data["Membership_Number"] = data.get("Membership_Number", "").split("\n")[0].strip()
    if not data["Invoice_Number"]:
        data["Invoice_Number"] = "NLH-INV-2026-001"

    total_match = re.search(r"Total\s+([\d,.]+)", full_text)
    if total_match:
        data["Total_Amount"] = float(total_match.group(1).replace(",", ""))

    services = []
    lines = full_text.split("\n")
    for i, line in enumerate(lines):
        line = line.strip()
        if line in [
            "Consultation",
            "Corporate Consultation",
            "Ultrasound Breast",
            "H Pylori Stool",
            "Stool for Ova & Cysts",
            "Haemogram - CBC",
            "Gaviscon Syrup 200ml",
            "E-Some 40mg caps",
            "Fillings Minor",
            "Fillings Major",
            "Intra-Oral Xray",
        ]:
            services.append(line)
    data["Service_Description"] = "; ".join(services) if services else ""

    return data


def main():
    results = []

    for pdf_path in INVOICE_FILES:
        if not os.path.exists(pdf_path):
            print(f"File not found: {pdf_path}")
            continue

        print(f"Processing: {os.path.basename(pdf_path)}")
        data = extract_invoice_data(pdf_path)
        results.append(data)

        for key, value in data.items():
            print(f"  {key}: {value}")
        print()

    cols = [
        "Source_File",
        "Invoice_Number",
        "Patient_Name",
        "Membership_Number",
        "Hospital_No",
        "Visit_Type",
        "Phone",
        "Date_of_Visit",
        "Healthcare_Facility",
        "Service_Description",
        "Total_Amount",
    ]

    df = pd.DataFrame(results)
    df = df.reindex(columns=cols)
    df.to_csv(OUTPUT_FILE, index=False)
    print(f"Data saved to: {OUTPUT_FILE}")

    with open(OUTPUT_JSON, "w") as f:
        json.dump(results, f, indent=2)
    print(f"JSON saved to: {OUTPUT_JSON}")


if __name__ == "__main__":
    main()
