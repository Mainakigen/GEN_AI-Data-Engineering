# Eden Care Claims Analytics

A healthcare claims data pipeline with analytics dashboards and anomaly detection.

## Overview

This project processes healthcare claims data, extracts information from PDF invoices, builds a data warehouse using a star schema, and provides interactive dashboards for analytics.

## Project Structure

```
Eden care/
├── app.py                    # Dash dashboard application
├── run_pipeline.py           # Main pipeline orchestration
├── star_schema.py            # Data warehouse setup & queries
├── extract_claim_data.py     # PDF invoice extraction (OCR)
├── clean_claim_data.py       # Data cleaning & normalization
├── generate_synthetic_claims.py # Synthetic data generation
├── write_to_db.py            # Database writing utilities
├── requirements.txt          # Python dependencies
├── .env                       # Environment variables (do not commit)
├── synthetic_claims_dataset.csv
├── invoice_data_v2.csv
├── anomalies.json
├── data_warehouse.db
└── README.md
```

## Requirements

- Python 3.8+
- PostgreSQL
- Tesseract OCR (for PDF extraction)

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure database:**
   Create a `.env` file with:
   ```
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=postgres
   DB_USER=postgres
   DB_PASSWORD=your_password
   ```

3. **Install Tesseract OCR:**
   Download from https://github.com/UB-Mannheim/tesseract/wiki

## Running the Pipeline

**Full pipeline (extract → clean → generate → build warehouse → run dashboards):**
```bash
python run_pipeline.py
```

**Individual scripts:**
```bash
python extract_claim_data.py   # Extract data from PDF invoices
python clean_claim_data.py     # Clean and normalize data
python generate_synthetic_claims.py  # Generate synthetic claims
python star_schema.py          # Build data warehouse
python app.py                  # Run dashboard
```

## Dashboards

The application provides three dashboards:

1. **Executive Summary** - Total claims, payments by facility, claims trends
2. **Operational Metrics** - Claims by care type, status distribution, top procedures
3. **ML Insights** - Amount distribution, fraud detection, anomaly analysis

Access at: http://localhost:8050

## Data Warehouse Schema

- **Fact Table:** `fact_claims` - Main claims data
- **Dimension Tables:**
  - `dim_members` - Patient information
  - `dim_providers` - Healthcare providers/facilities
  - `dim_date` - Date dimensions
  - `dim_diagnosis` - Diagnosis codes (ICD-10)
  - `dim_care_type` - Type of care categories
  - `dim_invoices` - Invoice data
  - `dim_claim_line_items` - Line item details