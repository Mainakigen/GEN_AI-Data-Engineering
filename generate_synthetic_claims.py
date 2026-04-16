import pandas as pd
import numpy as np
from faker import Faker
import random
import os
from datetime import datetime, timedelta

fake = Faker()
Faker.seed(42)
np.random.seed(42)
random.seed(42)

INPUT_CSV = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
OUTPUT_CSV = r"C:\Users\Laptop\Documents\Eden care\synthetic_claims_dataset.csv"

PROCEDURE_RANGES = {
    "Consultation": (1500, 5000),
    "Corporate Consultation": (2000, 6000),
    "Ultrasound Breast": (3000, 8000),
    "H Pylori Stool": (1500, 3500),
    "Stool for Ova & Cysts": (1000, 2500),
    "Haemogram - CBC": (800, 2000),
    "Gaviscon Syrup 200ml": (500, 1500),
    "E-Some 40mg caps": (800, 1800),
    "Fillings Minor": (4000, 8000),
    "Fillings Major": (8000, 12000),
    "Intra-Oral Xray": (1500, 4000),
    "Dental Extraction": (3000, 7000),
    "Root Canal Treatment": (8000, 20000),
    "Dental Crown": (15000, 35000),
    "Teeth Cleaning": (2000, 5000),
    "X-Ray Chest": (1500, 4000),
    "ECG": (2000, 5000),
    "Blood Pressure Monitor": (500, 1500),
    "Glucose Test": (300, 800),
    "Typhoid Test": (1000, 2500),
    "Malaria Test": (500, 1500),
    "HIV Test": (500, 1200),
    "Pregnancy Test": (500, 1000),
    "Antenatal Care": (3000, 8000),
    "Delivery Normal": (15000, 40000),
    "Caesarean Section": (40000, 80000),
    "Appendectomy": (50000, 100000),
    "Hernia Repair": (40000, 90000),
    "Cataract Surgery": (60000, 120000),
    "Physiotherapy Session": (2000, 6000),
    "Vaccination": (500, 3000),
    "Annual Checkup": (5000, 15000),
}

DIAGNOSES = [
    ("Upper Respiratory Tract Infection", "J06.9"),
    ("Gastritis", "K29.7"),
    ("UTI", "N39.0"),
    ("Hypertension", "I10"),
    ("Diabetes Mellitus Type 2", "E11.9"),
    ("Asthma", "J45.9"),
    ("Malaria", "B54"),
    ("Typhoid Fever", "A01.0"),
    ("Migraine", "R51"),
    ("Acute Bronchitis", "J20.9"),
    ("Pneumonia", "J18.9"),
    ("Gastroenteritis", "K52.9"),
    ("Dental Caries", "K02.0"),
    ("Periodontitis", "K05.6"),
    ("Urinary Tract Infection", "N39.9"),
    ("Eye Infection", "H57.0"),
    ("Skin Infection", "L08.9"),
    ("Allergic Rhinitis", "J30.9"),
    ("Anxiety Disorder", "F41.9"),
    ("Depression", "F32.9"),
]

CARE_TYPES = [
    "Outpatient",
    "Optical",
    "Dental",
    "Maternity",
    "Surgical",
    "Medical",
    "Physiotherapy",
]

SPECIALIZATIONS = [
    "Family Physician",
    "Paediatric",
    "Obstetrics & Gynecology",
    "General Practitioner",
    "Dental Surgeon",
    "Optometrist",
    "Physiotherapist",
    " Cardiologist",
    "Physician",
]

MEDICAL_PRACTITIONERS = [
    "Wanjiku Mwangi",
    "Simon Roger",
    "Eric Abayo",
    "Grace Wanjiku",
    "John Kimani",
    "Sarah Ochieng",
    "David Odhiambo",
    "Grace Akinyi",
    "Peter Maina",
    "Mary Njoroge",
    "James Kariuki",
    "Faith Awuor",
    "Robert Ouma",
    "Elizabeth Atieno",
    "Michael Otieno",
    "Jennifer Chebet",
    "Daniel Safari",
    "Catherine Kemunto",
    "Paul Langat",
    "Nancy Chepkoech",
]

HEALTHCARE_FACILITIES = [
    "Nairobi Lifecare Hospital",
    "Eden Care Medical Centre",
    "Westlands Health Clinic",
    "Parklands Medical Centre",
    "Karen Hospital",
    "Mombasa Road Medical Centre",
    "Kenyatta Hospital",
    "Nairobi South Hospital",
    "Ruaraka Health Centre",
    "Kilimani Medical Centre",
]


def generate_member_number():
    return f"{random.randint(1536000, 1539999)}"


def generate_procedure():
    return random.choice(list(PROCEDURE_RANGES.keys()))


def get_approved_tariff(procedure):
    if procedure in PROCEDURE_RANGES:
        return PROCEDURE_RANGES[procedure]
    return (2000, 10000)


def generate_amounts(procedure, is_anomaly=False):
    min_amt, max_amt = get_approved_tariff(procedure)
    if is_anomaly:
        excess = random.uniform(1.2, 2.0)
        billed = int(max_amt * excess)
    else:
        billed = random.randint(min_amt, max_amt)
    claimed = billed
    return billed, claimed


def generate_claim(claim_id, is_anomaly=False, duplicate_of=None):
    if duplicate_of:
        record = duplicate_of.copy()
        record["Visit_ID"] = claim_id
        record["Fraud_Flag"] = True
        record["Anomaly_Type"] = "Duplicate"
        return record

    membership_number = generate_member_number()
    surname = fake.last_name()
    firstname = fake.first_name()
    dob = fake.date_of_birth(minimum_age=18, maximum_age=65)
    gender = random.choice(["M", "F"])
    phone = f"07{random.randint(1, 9)}{random.randint(100000, 999999)}"
    email = f"{firstname.lower()}.{surname.lower()}@{random.choice(['gmail.com', 'edencaremedical.com', 'yahoo.com', 'outlook.com'])}"

    practitioner = random.choice(MEDICAL_PRACTITIONERS)
    specialization = random.choice(SPECIALIZATIONS)
    facility = random.choice(HEALTHCARE_FACILITIES)

    treatment_date = fake.date_between(start_date="-2y", end_date="today")
    procedure = generate_procedure()
    diagnosis, icd10 = random.choice(DIAGNOSES)
    care_type = random.choice(CARE_TYPES)

    billed, claimed = generate_amounts(procedure, is_anomaly)

    invoice_provider = practitioner
    claim_provider = practitioner

    anomaly_type = None
    if is_anomaly:
        anomaly_choice = random.choice(
            ["excess_amount", "provider_mismatch", "duplicate"]
        )
        if anomaly_choice == "excess_amount":
            billed, claimed = generate_amounts(procedure, is_anomaly=True)
            anomaly_type = "Amount Exceeds Tariff"
        elif anomaly_choice == "provider_mismatch":
            claim_provider = random.choice(
                [p for p in MEDICAL_PRACTITIONERS if p != practitioner]
            )
            anomaly_type = "Provider Mismatch"
        else:
            anomaly_type = "Duplicate"

    record = {
        "Source_File": "",
        "Visit_ID": claim_id,
        "Membership_Number": membership_number,
        "Surname": surname,
        "Firstname": firstname,
        "Date_of_Birth": dob.strftime("%d/%m/%Y"),
        "Gender": gender,
        "Cellphone": phone,
        "Email": email,
        "Medical_Practitioner": practitioner,
        "Specialization": specialization,
        "Treatment_Date": treatment_date.strftime("%d/%m/%Y"),
        "Healthcare_Facility": facility,
        "Referring_Doctor": "",
        "Type_of_Care": care_type,
        "Final_Diagnosis": diagnosis,
        "Total_Billed": billed,
        "Total_Claimed": claimed,
        "Membership_Number_Normalized": int(membership_number),
        "Medical_Practitioner_Normalized": practitioner,
        "Treatment_Date_ISO": treatment_date.isoformat(),
        "Date_of_Birth_ISO": dob.isoformat(),
        "Age": (datetime.now().date() - dob).days // 365,
        "ICD10_Code": icd10,
        "Type_of_Care_Normalized": care_type,
        "Healthcare_Facility_Normalized": facility,
        "Fraud_Flag": is_anomaly,
        "Invoice_Provider": invoice_provider,
        "Claim_Provider": claim_provider,
        "Approved_Tariff_Min": get_approved_tariff(procedure)[0],
        "Approved_Tariff_Max": get_approved_tariff(procedure)[1],
        "Anomaly_Type": anomaly_type if is_anomaly else "",
    }
    return record


def load_real_data():
    if os.path.exists(INPUT_CSV):
        df = pd.read_csv(INPUT_CSV)
        print(f"Loaded {len(df)} real records from {INPUT_CSV}")
        return df
    return pd.DataFrame()


def main():
    print("Loading real data...")
    real_df = load_real_data()

    print("Generating synthetic claims...")
    num_synthetic = random.randint(200, 500)
    print(f"Target synthetic records: {num_synthetic}")

    anomaly_rate = random.uniform(0.05, 0.10)
    num_anomalies = int(num_synthetic * anomaly_rate)
    print(f"Anomaly rate: {anomaly_rate:.1%} ({num_anomalies} anomalies)")

    records = []

    for i in range(1, num_synthetic + 1):
        is_anomaly = i <= num_anomalies
        record = generate_claim(20000000 + i, is_anomaly=is_anomaly)
        records.append(record)

    synthetic_df = pd.DataFrame(records)

    cols = [
        "Source_File",
        "Visit_ID",
        "Membership_Number",
        "Surname",
        "Firstname",
        "Date_of_Birth",
        "Gender",
        "Cellphone",
        "Email",
        "Medical_Practitioner",
        "Specialization",
        "Treatment_Date",
        "Healthcare_Facility",
        "Referring_Doctor",
        "Type_of_Care",
        "Final_Diagnosis",
        "Total_Billed",
        "Total_Claimed",
        "Membership_Number_Normalized",
        "Medical_Practitioner_Normalized",
        "Treatment_Date_ISO",
        "Date_of_Birth_ISO",
        "Age",
        "ICD10_Code",
        "Type_of_Care_Normalized",
        "Healthcare_Facility_Normalized",
        "Fraud_Flag",
        "Invoice_Provider",
        "Claim_Provider",
        "Approved_Tariff_Min",
        "Approved_Tariff_Max",
        "Anomaly_Type",
    ]

    synthetic_df = synthetic_df.reindex(columns=cols)

    if not real_df.empty:
        real_df["Fraud_Flag"] = real_df.get("Fraud_Flag", False)

        missing_cols = set(cols) - set(real_df.columns)
        for col in missing_cols:
            if col not in real_df.columns:
                real_df[col] = ""

        real_df = real_df.reindex(columns=cols)

        combined_df = pd.concat([real_df, synthetic_df], ignore_index=True)
    else:
        combined_df = synthetic_df

    combined_df.to_csv(OUTPUT_CSV, index=False)
    print(f"Saved {len(combined_df)} total records to {OUTPUT_CSV}")

    fraud_count = combined_df["Fraud_Flag"].sum()
    print(f"Fraud flags: {fraud_count} ({fraud_count / len(combined_df) * 100:.1f}%)")

    duplicate_count = (combined_df["Anomaly_Type"] == "Duplicate").sum()
    excess_count = (combined_df["Anomaly_Type"] == "Amount Exceeds Tariff").sum()
    mismatch_count = (combined_df["Anomaly_Type"] == "Provider Mismatch").sum()
    print(f"  Duplicates: {duplicate_count}")
    print(f"  Amount Exceeds Tariff: {excess_count}")
    print(f"  Provider Mismatch: {mismatch_count}")


if __name__ == "__main__":
    main()
