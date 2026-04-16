import pandas as pd
import json
import re
from datetime import datetime, timedelta
from typing import Optional

CLAIM_DATA_FILE = r"C:\Users\Laptop\Documents\Eden care\claim_forms_data.csv"
INVOICE_DATA_FILE = r"C:\Users\Laptop\Documents\Eden care\invoice_data_v2.json"
OUTPUT_CLAIMS_FILE = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
OUTPUT_ANOMALIES_FILE = r"C:\Users\Laptop\Documents\Eden care\anomalies.json"

ICD10_MAPPING = {
    "upper respiratory tract infection": "J06.9",
    "urti": "J06.9",
    "gastritis": "K29.7",
    "uti": "N39.0",
    "urinary tract infection": "N39.0",
    "diabetes": "E11.9",
    "hypertension": "I10",
    "fever": "R50.9",
    "cough": "R05",
    "headache": "R51",
    "malaria": "B54",
    "typhoid": "A01.0",
    "pneumonia": "J18.9",
    "asthma": "J45.9",
    "arthritis": "M79.9",
    "back pain": "M54.5",
    "allergic rhinitis": "J30.9",
    "conjunctivitis": "H10.9",
    "otitis media": "H66.9",
    "tonsillitis": "J36",
    "bronchitis": "J40",
    "anemia": "D64.9",
}

DIAGNOSIS_AGE_INCONSISTENCIES = {
    "J06.9": {"min_age": 0, "max_age": 100},
    "K29.7": {"min_age": 10, "max_age": 100},
    "N39.0": {"min_age": 1, "max_age": 100},
    "I10": {"min_age": 30, "max_age": 100},
    "E11.9": {"min_age": 20, "max_age": 100},
    "M54.5": {"min_age": 18, "max_age": 100},
    "J30.9": {"min_age": 0, "max_age": 60},
    "J36": {"min_age": 1, "max_age": 60},
}

VISIT_TYPE_MAPPING = {
    "outpatient": "Outpatient",
    "inpatient": "Inpatient",
    "optical": "Optical",
    "dental": "Dental",
    "emergency": "Emergency",
}

PROVIDER_CANONICAL_NAMES = {
    "wnajiku mwangi": "Wanjiku Mwangi",
    "simon roger": "Simon Roger",
    "eric abayo": "Eric Abayo",
    "dr wanjiku mwangi": "Wanjiku Mwangi",
    "dr simon roger": "Simon Roger",
    "dr eric abayo": "Eric Abayo",
}

KNOWN_FACILITIES = {
    "nairobi lifecare hospital": "Nairobi Lifecare Hospital",
    "eden care medical centre": "Eden Care Medical Centre",
    "kenyatta national hospital": "Kenyatta National Hospital",
}


def parse_date(date_str: str) -> Optional[str]:
    if not date_str or pd.isna(date_str):
        return None

    date_str = str(date_str).strip()

    formats = [
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d %m %Y",
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%b-%Y",
        "%d %b %Y",
    ]

    month_map = {
        "jan": 1,
        "feb": 2,
        "mar": 3,
        "apr": 4,
        "may": 5,
        "jun": 6,
        "jul": 7,
        "aug": 8,
        "sep": 9,
        "oct": 10,
        "nov": 11,
        "dec": 12,
    }

    for fmt in formats:
        try:
            dt = datetime.strptime(date_str, fmt)
            return dt.strftime("%Y-%m-%d")
        except ValueError:
            continue

    match = re.match(r"(\d{1,2})\s+(\w+)\s+(\d{4})", date_str.lower())
    if match:
        day, month_name, year = match.groups()
        if month_name in month_map:
            try:
                dt = datetime(int(year), month_map[month_name], int(day))
                return dt.strftime("%Y-%m-%d")
            except ValueError:
                pass

    return date_str


def calculate_age(birth_date_str: str, reference_date_str: str) -> Optional[int]:
    birth_date = parse_date(birth_date_str)
    reference_date = parse_date(reference_date_str)

    if not birth_date or not reference_date:
        return None

    try:
        birth_dt = datetime.strptime(birth_date, "%Y-%m-%d")
        ref_dt = datetime.strptime(reference_date, "%Y-%m-%d")
        age = ref_dt.year - birth_dt.year
        if (ref_dt.month, ref_dt.day) < (birth_dt.month, birth_dt.day):
            age -= 1
        return age
    except:
        return None


def normalize_member_id(member_id: str) -> str:
    if not member_id or pd.isna(member_id):
        return ""

    member_id = str(member_id).strip()
    member_id = re.sub(r"[^\d]", "", member_id)

    if len(member_id) < 7:
        member_id = member_id.zfill(7)

    return member_id


def normalize_provider_name(provider_name: str) -> str:
    if not provider_name or pd.isna(provider_name):
        return ""

    provider_name = str(provider_name).strip().lower()

    return PROVIDER_CANONICAL_NAMES.get(provider_name, provider_name.title())


def map_diagnosis_to_icd10(diagnosis: str) -> Optional[str]:
    if not diagnosis or pd.isna(diagnosis):
        return None

    diagnosis = str(diagnosis).strip().lower()

    for key, code in ICD10_MAPPING.items():
        if key in diagnosis:
            return code

    return None


def check_diagnosis_age_consistency(icd10_code: str, age: int) -> bool:
    if not icd10_code or age is None:
        return False

    if icd10_code in DIAGNOSIS_AGE_INCONSISTENCIES:
        constraints = DIAGNOSIS_AGE_INCONSISTENCIES[icd10_code]
        return constraints["min_age"] <= age <= constraints["max_age"]

    return True


def load_invoice_totals() -> dict:
    invoice_totals = {}
    try:
        with open(INVOICE_DATA_FILE, "r") as f:
            invoices = json.load(f)
        for inv in invoices:
            membership = normalize_member_id(inv.get("Membership_Number", ""))
            date = parse_date(inv.get("Date_of_Visit", ""))
            key = f"{membership}_{date}"
            invoice_totals[key] = {
                "amount": inv.get("Total_Amount", 0),
                "facility": inv.get("Healthcare_Facility", ""),
                "provider": inv.get("Medical_Practitioner", ""),
            }
    except Exception as e:
        print(f"Warning: Could not load invoice data: {e}")

    return invoice_totals


def detect_anomalies(claims_df: pd.DataFrame, invoice_totals: dict) -> list:
    anomalies = []

    for idx, row in claims_df.iterrows():
        membership = normalize_member_id(row.get("Membership_Number", ""))
        treatment_date = row.get("Treatment_Date_ISO", "")
        visit_type = str(row.get("Type_of_Care", "")).lower()
        provider = normalize_provider_name(row.get("Medical_Practitioner", ""))
        icd10 = row.get("ICD10_Code")
        age = row.get("Age")

        matched_invoice = None
        if treatment_date:
            try:
                claim_date = datetime.strptime(treatment_date, "%Y-%m-%d")
                for key, inv_data in invoice_totals.items():
                    if key.startswith(f"{membership}_"):
                        inv_date_str = key.split("_")[1]
                        try:
                            inv_date = datetime.strptime(inv_date_str, "%Y-%m-%d")
                            date_diff = abs((claim_date - inv_date).days)
                            if date_diff <= 30:
                                matched_invoice = (key, inv_data)
                                break
                        except:
                            pass
            except:
                pass

        if matched_invoice:
            inv_key, inv_data = matched_invoice
            invoice_amount = inv_data["amount"]
            claimed_amount = row.get("Total_Claimed", 0)

            if abs(invoice_amount - claimed_amount) > 0.01:
                anomalies.append(
                    {
                        "claim_id": row.get("Visit_ID"),
                        "type": "FRAUD_INVOICE_MISMATCH",
                        "severity": "HIGH",
                        "description": f"Invoice total ({invoice_amount}) does not match claimed amount ({claimed_amount})",
                        "membership": membership,
                    }
                )

            inv_facility = inv_data.get("facility", "").lower()
            claim_facility = str(row.get("Healthcare_Facility", "")).lower()
            if inv_facility and claim_facility and inv_facility != claim_facility:
                anomalies.append(
                    {
                        "claim_id": row.get("Visit_ID"),
                        "type": "PROVIDER_MISMATCH",
                        "severity": "MEDIUM",
                        "description": f"Facility mismatch: Invoice has '{inv_facility}', Claim has '{claim_facility}'",
                        "membership": membership,
                    }
                )
        else:
            anomalies.append(
                {
                    "claim_id": row.get("Visit_ID"),
                    "type": "NO_INVOICE_MATCH",
                    "severity": "LOW",
                    "description": f"No matching invoice found for membership {membership}",
                    "membership": membership,
                }
            )

        if icd10 and age is not None:
            if not check_diagnosis_age_consistency(icd10, age):
                anomalies.append(
                    {
                        "claim_id": row.get("Visit_ID"),
                        "type": "DEMOGRAPHIC_DIAGNOSIS_INCONSISTENCY",
                        "severity": "MEDIUM",
                        "description": f"Diagnosis {icd10} is unusual for patient age {age}",
                        "membership": membership,
                    }
                )

        if treatment_date:
            try:
                current_date = datetime.strptime(treatment_date, "%Y-%m-%d")
                days_ahead = (current_date - datetime.now()).days
                if days_ahead > 30:
                    anomalies.append(
                        {
                            "claim_id": row.get("Visit_ID"),
                            "type": "DATE_GAP",
                            "severity": "LOW",
                            "description": f"Future treatment date detected: {treatment_date}",
                            "membership": membership,
                        }
                    )
            except:
                pass

    return anomalies


def main():
    print("Starting claim data cleaning and validation...")

    claims_df = pd.read_csv(CLAIM_DATA_FILE)
    print(f"Loaded {len(claims_df)} claims")

    invoice_totals = load_invoice_totals()
    print(f"Loaded {len(invoice_totals)} invoices for cross-reference")

    print("Applying cleaning rules...")

    claims_df["Membership_Number_Normalized"] = claims_df["Membership_Number"].apply(
        normalize_member_id
    )
    claims_df["Medical_Practitioner_Normalized"] = claims_df[
        "Medical_Practitioner"
    ].apply(normalize_provider_name)
    claims_df["Treatment_Date_ISO"] = claims_df["Treatment_Date"].apply(parse_date)
    claims_df["Date_of_Birth_ISO"] = claims_df["Date_of_Birth"].apply(parse_date)

    claims_df["Age"] = claims_df.apply(
        lambda row: calculate_age(
            row.get("Date_of_Birth", ""), row.get("Treatment_Date", "")
        ),
        axis=1,
    )

    claims_df["ICD10_Code"] = claims_df["Final_Diagnosis"].apply(map_diagnosis_to_icd10)

    claims_df["Type_of_Care_Normalized"] = (
        claims_df["Type_of_Care"]
        .map(VISIT_TYPE_MAPPING)
        .fillna(claims_df["Type_of_Care"])
    )

    claims_df["Healthcare_Facility_Normalized"] = (
        claims_df["Healthcare_Facility"]
        .str.lower()
        .map(KNOWN_FACILITIES)
        .fillna(claims_df["Healthcare_Facility"])
    )

    invoice_totals_by_member = {}
    for key, inv_data in invoice_totals.items():
        membership = key.split("_")[0]
        if membership not in invoice_totals_by_member:
            invoice_totals_by_member[membership] = inv_data

    claims_df["Fraud_Flag"] = False
    for idx, row in claims_df.iterrows():
        membership = normalize_member_id(row.get("Membership_Number", ""))

        if membership in invoice_totals_by_member:
            invoice_amount = invoice_totals_by_member[membership]["amount"]
            claimed_amount = row.get("Total_Claimed", 0)
            if abs(invoice_amount - claimed_amount) > 0.01:
                claims_df.at[idx, "Fraud_Flag"] = True

    claims_df.to_csv(OUTPUT_CLAIMS_FILE, index=False)
    print(f"Cleaned data saved to: {OUTPUT_CLAIMS_FILE}")

    anomalies = detect_anomalies(claims_df, invoice_totals)

    with open(OUTPUT_ANOMALIES_FILE, "w") as f:
        json.dump(anomalies, f, indent=2)
    print(f"Anomalies saved to: {OUTPUT_ANOMALIES_FILE}")
    print(f"Found {len(anomalies)} anomalies")

    fraud_count = len([a for a in anomalies if a["type"] == "FRAUD_INVOICE_MISMATCH"])
    print(f"  - Fraud flags: {fraud_count}")

    summary = {
        "total_claims": len(claims_df),
        "claims_with_icd10": claims_df["ICD10_Code"].notna().sum(),
        "fraud_flags": claims_df["Fraud_Flag"].sum(),
        "total_anomalies": len(anomalies),
    }
    print(f"\nSummary: {summary}")


if __name__ == "__main__":
    main()
