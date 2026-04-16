import os
import csv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy import Column, Integer, String, Float, Date, Boolean
from dotenv import load_dotenv
from urllib.parse import quote_plus
from datetime import datetime

load_dotenv()

DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")

DATABASE_URL = f"postgresql://{quote_plus(DB_USER)}:{quote_plus(DB_PASSWORD)}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

Base = declarative_base()


class DimPatient(Base):
    __tablename__ = "dim_patient"
    __table_args__ = {"schema": "gen_ai"}

    patient_sk = Column(Integer, primary_key=True, autoincrement=True)
    membership_number = Column(String(50), unique=True)
    surname = Column(String(100))
    firstname = Column(String(100))
    date_of_birth = Column(Date)
    gender = Column(String(10))
    cellphone = Column(String(50))
    email = Column(String(100))
    age = Column(Integer)


class DimMedicalPractitioner(Base):
    __tablename__ = "dim_medical_practitioner"
    __table_args__ = {"schema": "gen_ai"}

    practitioner_sk = Column(Integer, primary_key=True, autoincrement=True)
    practitioner_name = Column(String(100))
    specialization = Column(String(100))


class DimHealthcareFacility(Base):
    __tablename__ = "dim_healthcare_facility"
    __table_args__ = {"schema": "gen_ai"}

    facility_sk = Column(Integer, primary_key=True, autoincrement=True)
    facility_name = Column(String(100))
    facility_type = Column(String(50))


class DimDate(Base):
    __tablename__ = "dim_date"
    __table_args__ = {"schema": "gen_ai"}

    date_sk = Column(Integer, primary_key=True)
    full_date = Column(Date)
    day_of_week = Column(Integer)
    day_name = Column(String(10))
    month = Column(Integer)
    month_name = Column(String(10))
    quarter = Column(Integer)
    year = Column(Integer)
    is_weekend = Column(Boolean)


class DimInvoice(Base):
    __tablename__ = "dim_invoice"
    __table_args__ = {"schema": "gen_ai"}

    invoice_sk = Column(Integer, primary_key=True, autoincrement=True)
    invoice_number = Column(String(50), unique=True)
    source_file = Column(String(255))
    hospital_no = Column(String(50))
    visit_type = Column(String(50))
    date_of_visit = Column(String(50))
    service_description = Column(String(500))
    total_amount = Column(Float)


class FactClaim(Base):
    __tablename__ = "fact_claims"
    __table_args__ = {"schema": "gen_ai"}

    claim_sk = Column(Integer, primary_key=True, autoincrement=True)
    visit_id = Column(Integer)
    membership_number = Column(String(50))
    patient_sk = Column(Integer)
    practitioner_sk = Column(Integer)
    facility_sk = Column(Integer)
    treatment_date_sk = Column(Integer)
    invoice_sk = Column(Integer)
    referring_doctor = Column(String(100))
    type_of_care = Column(String(50))
    final_diagnosis = Column(String(200))
    icd10_code = Column(String(20))
    total_billed = Column(Float)
    total_claimed = Column(Float)
    fraud_flag = Column(Boolean)


def load_dim_patients(session):
    csv_file = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
    patients = {}
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            mem_num = row["Membership_Number_Normalized"]
            if mem_num not in patients:
                dob_str = row.get("Date_of_Birth_ISO", "")
                dob = None
                if dob_str:
                    try:
                        dob = datetime.strptime(dob_str, "%Y-%m-%d").date()
                    except:
                        pass
                patient = DimPatient(
                    membership_number=mem_num,
                    surname=row.get("Surname", ""),
                    firstname=row.get("Firstname", ""),
                    date_of_birth=dob,
                    gender=row.get("Gender", ""),
                    cellphone=str(row.get("Cellphone", "")),
                    email=row.get("Email", ""),
                    age=int(row.get("Age", 0)) if row.get("Age") else None,
                )
                session.add(patient)
                session.flush()
                patients[mem_num] = patient.patient_sk
    session.commit()
    return patients


def load_dim_practitioners(session):
    csv_file = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
    practitioners = {}
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row.get("Medical_Practitioner_Normalized", "")
            spec = row.get("Specialization", "")
            if name and name not in practitioners:
                practitioner = DimMedicalPractitioner(
                    practitioner_name=name,
                    specialization=spec,
                )
                session.add(practitioner)
                session.flush()
                practitioners[name] = practitioner.practitioner_sk
    session.commit()
    return practitioners


def load_dim_facilities(session):
    csv_file = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
    facilities = {}
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            name = row.get("Healthcare_Facility_Normalized", "")
            if name and name not in facilities:
                facility = DimHealthcareFacility(facility_name=name)
                session.add(facility)
                session.flush()
                facilities[name] = facility.facility_sk
    session.commit()
    return facilities


def load_dim_date(session):
    csv_file = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
    dates = {}
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            date_str = row.get("Treatment_Date_ISO", "")
            if date_str and date_str not in dates:
                try:
                    dt = datetime.strptime(date_str, "%Y-%m-%d")
                    date_sk = int(dt.strftime("%Y%m%d"))
                    date_dim = DimDate(
                        date_sk=date_sk,
                        full_date=dt.date(),
                        day_of_week=dt.weekday(),
                        day_name=dt.strftime("%A"),
                        month=dt.month,
                        month_name=dt.strftime("%B"),
                        quarter=(dt.month - 1) // 3 + 1,
                        year=dt.year,
                        is_weekend=dt.weekday() >= 5,
                    )
                    session.add(date_dim)
                    session.flush()
                    dates[date_str] = date_sk
                except:
                    pass
    session.commit()
    return dates


def load_dim_invoices(session):
    csv_file = r"C:\Users\Laptop\Documents\Eden care\invoice_data_v2.csv"
    invoices = {}
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            inv_num = row["Invoice_Number"]
            invoice = DimInvoice(
                invoice_number=inv_num,
                source_file=row["Source_File"],
                hospital_no=row["Hospital_No"],
                visit_type=row["Visit_Type"],
                date_of_visit=row["Date_of_Visit"],
                service_description=row["Service_Description"],
                total_amount=float(row["Total_Amount"]),
            )
            session.add(invoice)
            session.flush()
            invoices[inv_num] = invoice.invoice_sk
    session.commit()
    return invoices


def load_fact_claims(
    session, patient_map, practitioner_map, facility_map, date_map, invoice_map
):
    csv_file = r"C:\Users\Laptop\Documents\Eden care\cleaned_claims.csv"
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            mem_num = row["Membership_Number_Normalized"]
            practitioner_name = row.get("Medical_Practitioner_Normalized", "")
            facility_name = row.get("Healthcare_Facility_Normalized", "")
            date_str = row.get("Treatment_Date_ISO", "")

            visit_id_val = int(row.get("Visit_ID", 0)) if row.get("Visit_ID") else 0
            invoice_num = f"NLH-INV-2026-{visit_id_val % 1000:03d}"

            claim = FactClaim(
                visit_id=int(row["Visit_ID"]) if row.get("Visit_ID") else None,
                membership_number=mem_num,
                patient_sk=patient_map.get(mem_num),
                practitioner_sk=practitioner_map.get(practitioner_name),
                facility_sk=facility_map.get(facility_name),
                treatment_date_sk=date_map.get(date_str),
                invoice_sk=invoice_map.get(invoice_num),
                referring_doctor=row.get("Referring_Doctor", ""),
                type_of_care=row.get("Type_of_Care_Normalized", ""),
                final_diagnosis=row.get("Final_Diagnosis", ""),
                icd10_code=row.get("ICD10_Code", ""),
                total_billed=float(row["Total_Billed"])
                if row.get("Total_Billed")
                else 0,
                total_claimed=float(row["Total_Claimed"])
                if row.get("Total_Claimed")
                else 0,
                fraud_flag=bool(row.get("Fraud_Flag", "False")),
            )
            session.add(claim)
    session.commit()


def main():
    engine_with_schema = create_engine(DATABASE_URL, pool_pre_ping=True)

    import psycopg2

    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )
    conn.autocommit = True
    cursor = conn.cursor()
    cursor.execute("CREATE SCHEMA IF NOT EXISTS gen_ai")
    cursor.close()
    conn.close()

    with engine_with_schema.connect() as conn:
        conn.execute(text("SET search_path TO gen_ai"))
        for table in Base.metadata.sorted_tables:
            table.create(bind=conn, checkfirst=True)
        conn.commit()

    Session = sessionmaker(bind=engine_with_schema)
    session = Session()

    print("Loading dimension: dim_patient")
    patient_map = load_dim_patients(session)
    print(f"  Loaded {len(patient_map)} patients")

    print("Loading dimension: dim_medical_practitioner")
    practitioner_map = load_dim_practitioners(session)
    print(f"  Loaded {len(practitioner_map)} practitioners")

    print("Loading dimension: dim_healthcare_facility")
    facility_map = load_dim_facilities(session)
    print(f"  Loaded {len(facility_map)} facilities")

    print("Loading dimension: dim_date")
    date_map = load_dim_date(session)
    print(f"  Loaded {len(date_map)} dates")

    print("Loading dimension: dim_invoice")
    invoice_map = load_dim_invoices(session)
    print(f"  Loaded {len(invoice_map)} invoices")

    print("Loading fact: fact_claims")
    load_fact_claims(
        session, patient_map, practitioner_map, facility_map, date_map, invoice_map
    )
    print("  Loaded fact claims")

    print("\nData successfully written to gen_ai schema!")
    session.close()
    engine_with_schema.dispose()


if __name__ == "__main__":
    main()
