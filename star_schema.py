import psycopg2
from psycopg2.extras import execute_values
import pandas as pd
import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

SYNTHETIC_CLAIMS_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "synthetic_claims_dataset.csv"
)
INVOICE_DATA_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "invoice_data_v2.csv"
)


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, database=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )


def insert_dataframe(conn, table_name, df, use_serial=True):
    if df.empty:
        return
    cursor = conn.cursor()
    columns = list(df.columns)
    if use_serial and len(columns) > 0:
        columns = columns[1:]
    placeholders = ["%s"] * len(columns)
    insert_sql = f"INSERT INTO {table_name} ({', '.join(columns)}) VALUES ({', '.join(placeholders)})"
    for _, row in df.iterrows():
        row_data = tuple(row)
        if use_serial and len(row_data) > 0:
            row_data = row_data[1:]
        cursor.execute(insert_sql, row_data)
    conn.commit()
    cursor.close()


def init_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("DROP TABLE IF EXISTS fact_claims CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_claim_line_items CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_invoices CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_members CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_providers CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_date CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_diagnosis CASCADE")
    cursor.execute("DROP TABLE IF EXISTS dim_care_type CASCADE")

    cursor.execute("""
        CREATE TABLE dim_members (
            member_id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            date_of_birth DATE,
            gender TEXT,
            phone TEXT,
            email TEXT,
            age INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE dim_providers (
            provider_id SERIAL PRIMARY KEY,
            name TEXT NOT NULL,
            specialization TEXT,
            facility_name TEXT,
            location TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE dim_date (
            date_id INTEGER PRIMARY KEY,
            date_of_service DATE NOT NULL,
            year INTEGER,
            month INTEGER,
            quarter INTEGER,
            day_of_week INTEGER,
            is_weekend INTEGER
        )
    """)

    cursor.execute("""
        CREATE TABLE dim_diagnosis (
            diagnosis_id SERIAL PRIMARY KEY,
            diagnosis_code TEXT,
            diagnosis_description TEXT,
            icd10_code TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE dim_care_type (
            care_type_id SERIAL PRIMARY KEY,
            type_of_care TEXT NOT NULL,
            category TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE dim_invoices (
            invoice_id SERIAL PRIMARY KEY,
            invoice_number TEXT,
            claim_id INTEGER,
            hospital_name TEXT,
            invoice_date DATE,
            total_kes REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE dim_claim_line_items (
            line_id SERIAL PRIMARY KEY,
            claim_id INTEGER,
            procedure_code TEXT,
            procedure_description TEXT,
            billed_amount REAL,
            copay_amount REAL,
            claimed_amount REAL
        )
    """)

    cursor.execute("""
        CREATE TABLE fact_claims (
            claim_id SERIAL PRIMARY KEY,
            visit_id INTEGER,
            member_id INTEGER,
            provider_id INTEGER,
            date_id INTEGER,
            diagnosis_id INTEGER,
            care_type_id INTEGER,
            invoice_id INTEGER,
            date_of_service DATE,
            type_of_care TEXT,
            status TEXT,
            total_billed REAL,
            total_claimed REAL,
            fraud_flag INTEGER,
            anomaly_type TEXT,
            FOREIGN KEY (member_id) REFERENCES dim_members(member_id),
            FOREIGN KEY (provider_id) REFERENCES dim_providers(provider_id),
            FOREIGN KEY (date_id) REFERENCES dim_date(date_id),
            FOREIGN KEY (diagnosis_id) REFERENCES dim_diagnosis(diagnosis_id),
            FOREIGN KEY (care_type_id) REFERENCES dim_care_type(care_type_id)
        )
    """)

    conn.commit()
    return conn


def load_and_normalize_data():
    df = pd.read_csv(SYNTHETIC_CLAIMS_PATH)

    if os.path.exists(INVOICE_DATA_PATH):
        df_invoices = pd.read_csv(INVOICE_DATA_PATH)
    else:
        df_invoices = pd.DataFrame()

    return df, df_invoices


def populate_dim_members(conn, df):
    cursor = conn.cursor()

    members = df[
        [
            "Membership_Number_Normalized",
            "Surname",
            "Firstname",
            "Date_of_Birth_ISO",
            "Gender",
            "Cellphone",
            "Email",
            "Age",
        ]
    ].drop_duplicates(subset=["Membership_Number_Normalized"])
    members = members.rename(
        columns={"Membership_Number_Normalized": "member_id", "Surname": "surname_temp"}
    )

    members["name"] = members["Firstname"] + " " + members["surname_temp"]
    members = members[
        [
            "member_id",
            "name",
            "Date_of_Birth_ISO",
            "Gender",
            "Cellphone",
            "Email",
            "Age",
        ]
    ]
    members.columns = [
        "member_id",
        "name",
        "date_of_birth",
        "gender",
        "phone",
        "email",
        "age",
    ]

    members = members.drop_duplicates(subset=["member_id"])
    members = members.dropna(subset=["member_id"])

    insert_dataframe(conn, "dim_members", members)
    conn.commit()


def populate_dim_providers(conn, df):
    cursor = conn.cursor()

    providers = df[
        [
            "Medical_Practitioner_Normalized",
            "Specialization",
            "Healthcare_Facility_Normalized",
        ]
    ].drop_duplicates(subset=["Medical_Practitioner_Normalized"])

    providers_list = []
    for idx, row in providers.iterrows():
        providers_list.append(
            {
                "provider_id": idx + 1,
                "name": row["Medical_Practitioner_Normalized"],
                "specialization": row["Specialization"],
                "facility_name": row["Healthcare_Facility_Normalized"],
                "location": "Kenya",
            }
        )

    providers = pd.DataFrame(providers_list)
    providers = providers[
        ["provider_id", "name", "specialization", "facility_name", "location"]
    ]
    providers = providers.drop_duplicates(subset=["provider_id"])
    insert_dataframe(conn, "dim_providers", providers)
    conn.commit()


def populate_dim_date(conn, df):
    cursor = conn.cursor()

    dates = df["Treatment_Date_ISO"].drop_duplicates()
    date_list = []
    for d in dates:
        if pd.notna(d):
            try:
                date = pd.to_datetime(d)
                date_id = int(date.strftime("%Y%m%d"))
                date_list.append(
                    {
                        "date_id": date_id,
                        "date_of_service": d,
                        "year": date.year,
                        "month": date.month,
                        "quarter": date.quarter,
                        "day_of_week": date.dayofweek,
                        "is_weekend": 1 if date.dayofweek >= 5 else 0,
                    }
                )
            except:
                pass

    df_dates = pd.DataFrame(date_list)
    df_dates = df_dates.drop_duplicates(subset=["date_id"])
    insert_dataframe(conn, "dim_date", df_dates, use_serial=False)
    conn.commit()


def populate_dim_diagnosis(conn, df):
    cursor = conn.cursor()

    diagnoses = df[["Final_Diagnosis", "ICD10_Code"]].drop_duplicates()
    diagnoses = diagnoses.rename(columns={"Final_Diagnosis": "diagnosis_description"})
    diagnoses = diagnoses.dropna(subset=["diagnosis_description"])
    diagnoses["diagnosis_id"] = range(1, len(diagnoses) + 1)
    diagnoses["diagnosis_code"] = diagnoses["ICD10_Code"]
    diagnoses["icd10_code"] = diagnoses["ICD10_Code"]
    diagnoses = diagnoses[
        ["diagnosis_id", "diagnosis_code", "diagnosis_description", "icd10_code"]
    ]

    diagnoses = diagnoses.drop_duplicates(subset=["diagnosis_id"])
    insert_dataframe(conn, "dim_diagnosis", diagnoses)
    conn.commit()


def populate_dim_care_type(conn, df):
    cursor = conn.cursor()

    care_types = df["Type_of_Care_Normalized"].drop_duplicates()
    care_type_list = []
    for ct in care_types:
        if pd.notna(ct):
            care_type_id = len(care_type_list) + 1
            category = ct
            care_type_list.append(
                {"care_type_id": care_type_id, "type_of_care": ct, "category": category}
            )

    df_care_types = pd.DataFrame(care_type_list)
    df_care_types = df_care_types.drop_duplicates(subset=["care_type_id"])
    insert_dataframe(conn, "dim_care_type", df_care_types)
    conn.commit()


def populate_dim_invoices(conn, df_invoices):
    if df_invoices.empty:
        return

    cursor = conn.cursor()

    invoices = df_invoices[
        [
            "Invoice_Number",
            "Membership_Number",
            "Hospital_No",
            "Healthcare_Facility",
            "Date_of_Visit",
            "Total_Amount",
        ]
    ].copy()
    invoices = invoices.rename(
        columns={
            "Invoice_Number": "invoice_number",
            "Membership_Number": "claim_id",
            "Hospital_No": "hospital_name",
            "Healthcare_Facility": "facility_temp",
            "Date_of_Visit": "invoice_date",
            "Total_Amount": "total_kes",
        }
    )
    invoices["invoice_id"] = range(1, len(invoices) + 1)
    invoices["hospital_name"] = invoices["facility_temp"]
    invoices = invoices[
        [
            "invoice_id",
            "invoice_number",
            "claim_id",
            "hospital_name",
            "invoice_date",
            "total_kes",
        ]
    ]

    invoices = invoices.drop_duplicates(subset=["invoice_id"])
    insert_dataframe(conn, "dim_invoices", invoices)
    conn.commit()


def populate_fact_claims(conn, df):
    cursor = conn.cursor()

    member_map = pd.read_sql("SELECT member_id, name FROM dim_members", conn)
    member_map["member_id_orig"] = member_map["name"].apply(
        lambda x: (
            df[df["Firstname"] + " " + df["Surname"] == x][
                "Membership_Number_Normalized"
            ].values[0]
            if len(df[df["Firstname"] + " " + df["Surname"] == x]) > 0
            else None
        )
    )
    member_dict = dict(
        zip(
            df["Membership_Number_Normalized"].drop_duplicates(),
            range(1, len(df["Membership_Number_Normalized"].drop_duplicates()) + 1),
        )
    )

    provider_map = pd.read_sql("SELECT provider_id, name FROM dim_providers", conn)
    provider_dict = dict(zip(provider_map["name"], provider_map["provider_id"]))

    date_map = pd.read_sql("SELECT date_id, date_of_service FROM dim_date", conn)
    date_dict = dict(zip(date_map["date_of_service"], date_map["date_id"]))

    diagnosis_map = pd.read_sql(
        "SELECT diagnosis_id, diagnosis_description FROM dim_diagnosis", conn
    )
    diagnosis_dict = dict(
        zip(diagnosis_map["diagnosis_description"], diagnosis_map["diagnosis_id"])
    )

    care_type_map = pd.read_sql(
        "SELECT care_type_id, type_of_care FROM dim_care_type", conn
    )
    care_type_dict = dict(
        zip(care_type_map["type_of_care"], care_type_map["care_type_id"])
    )

    invoice_map = pd.read_sql(
        "SELECT invoice_id, invoice_number FROM dim_invoices", conn
    )
    invoice_dict = dict(zip(invoice_map["invoice_number"], invoice_map["invoice_id"]))

    facts = []
    for idx, row in df.iterrows():
        member_id = member_dict.get(row["Membership_Number_Normalized"])
        provider_id = provider_dict.get(row["Medical_Practitioner_Normalized"])
        date_id = date_dict.get(row["Treatment_Date_ISO"])
        diagnosis_id = diagnosis_dict.get(row["Final_Diagnosis"])
        care_type_id = care_type_dict.get(row["Type_of_Care_Normalized"])

        invoice_id = None
        invoice_number = row.get("Invoice_Number")
        if invoice_number is not None and invoice_number != "":
            invoice_id = invoice_dict.get(invoice_number)

        fraud_flag = (
            1
            if row.get("Fraud_Flag", False) == True
            or row.get("Fraud_Flag", False) == "True"
            else 0
        )

        facts.append(
            {
                "claim_id": idx + 1,
                "visit_id": row.get("Visit_ID"),
                "member_id": member_id,
                "provider_id": provider_id,
                "date_id": date_id,
                "diagnosis_id": diagnosis_id,
                "care_type_id": care_type_id,
                "invoice_id": invoice_id,
                "date_of_service": row["Treatment_Date_ISO"],
                "type_of_care": row.get("Type_of_Care"),
                "status": "approved" if fraud_flag == 0 else "pending",
                "total_billed": row["Total_Billed"],
                "total_claimed": row["Total_Claimed"],
                "fraud_flag": fraud_flag,
                "anomaly_type": row.get("Anomaly_Type", ""),
            }
        )

    df_facts = pd.DataFrame(facts)
    insert_dataframe(conn, "fact_claims", df_facts)
    conn.commit()


def populate_claim_line_items(conn, df):
    cursor = conn.cursor()

    line_items = []
    for idx, row in df.iterrows():
        line_items.append(
            {
                "line_id": idx + 1,
                "claim_id": idx + 1,
                "procedure_code": row.get("ICD10_Code"),
                "procedure_description": row["Final_Diagnosis"],
                "billed_amount": row["Total_Billed"],
                "copay_amount": row["Total_Billed"] * 0.1,
                "claimed_amount": row["Total_Claimed"],
            }
        )

    df_line_items = pd.DataFrame(line_items)
    insert_dataframe(conn, "dim_claim_line_items", df_line_items)
    conn.commit()


def build_warehouse():
    print("Initializing star schema warehouse...")
    conn = init_database()

    print("Loading source data...")
    df, df_invoices = load_and_normalize_data()

    print("Populating dimension tables...")
    populate_dim_members(conn, df)
    populate_dim_providers(conn, df)
    populate_dim_date(conn, df)
    populate_dim_diagnosis(conn, df)
    populate_dim_care_type(conn, df)
    populate_dim_invoices(conn, df_invoices)
    populate_claim_line_items(conn, df)

    print("Populating fact tables...")
    populate_fact_claims(conn, df)

    conn.commit()
    conn.close()
    print("Warehouse built successfully")


def run_analytics_query(query):
    conn = get_db_connection()
    result = pd.read_sql(query, conn)
    conn.close()
    return result


def get_sample_queries():
    return {
        "total_claims_by_status": """
            SELECT status, COUNT(*) as count, SUM(total_billed) as total_billed, SUM(total_claimed) as total_claimed
            FROM fact_claims
            GROUP BY status
        """,
        "claims_by_care_type": """
            SELECT ct.type_of_care, COUNT(*) as count, SUM(fc.total_billed) as total_billed
            FROM fact_claims fc
            JOIN dim_care_type ct ON fc.care_type_id = ct.care_type_id
            GROUP BY ct.type_of_care
        """,
        "top_providers_by_claims": """
            SELECT p.name, p.specialization, COUNT(*) as claim_count, SUM(fc.total_claimed) as total_claimed
            FROM fact_claims fc
            JOIN dim_providers p ON fc.provider_id = p.provider_id
            GROUP BY p.provider_id
            ORDER BY claim_count DESC
            LIMIT 10
        """,
        "fraud_analysis": """
            SELECT fraud_flag, anomaly_type, COUNT(*) as count, SUM(total_claimed) as total_claimed
            FROM fact_claims
            WHERE fraud_flag = 1
            GROUP BY anomaly_type
        """,
        "claims_by_month": """
            SELECT d.year, d.month, COUNT(*) as claim_count, SUM(fc.total_claimed) as total_claimed
            FROM fact_claims fc
            JOIN dim_date d ON fc.date_id = d.date_id
            GROUP BY d.year, d.month
            ORDER BY d.year, d.month
        """,
        "member_demographics": """
            SELECT gender, COUNT(*) as count, AVG(age) as avg_age
            FROM dim_members
            GROUP BY gender
        """,
        "diagnosis_distribution": """
            SELECT dd.icd10_code, dd.diagnosis_description, COUNT(*) as count
            FROM fact_claims fc
            JOIN dim_diagnosis dd ON fc.diagnosis_id = dd.diagnosis_id
            GROUP BY dd.diagnosis_id
            ORDER BY count DESC
            LIMIT 20
        """,
    }


def main():
    build_warehouse()

    conn = get_db_connection()
    queries = get_sample_queries()

    print("\n" + "=" * 60)
    print("Sample Analytics Queries")
    print("=" * 60)

    for name, query in queries.items():
        print(f"\n--- {name} ---")
        try:
            result = pd.read_sql(query, conn)
            print(result.head(10).to_string())
        except Exception as e:
            print(f"Error: {e}")

    conn.close()


if __name__ == "__main__":
    main()
