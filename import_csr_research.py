
import re
from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
from pymongo import UpdateOne
from db_connection import connect_database


# -------------------------------------------------
# SETTINGS
# -------------------------------------------------

PROJECT_DIR = Path(r"D:\CSR_Company_Project")
INPUT_FILE = PROJECT_DIR / "output" / "CSR_4425_Bulk_Research.xlsx"

COMPANY_COLLECTION = "csr_companies"
RESEARCH_COLLECTION = "csr_research_records"

PROFILE_FIELDS = [
    "contact_person",
    "csr_mobile",
    "contact_email",
    "csr_sector",
    "sdgs",
    "csr_amount_last_year",
    "company_landline",
    "company_email",
    "website",
    "ho_location",
    "ho_address",
    "remarks",
]


def clean(value):
    if pd.isna(value):
        return ""
    value = str(value).strip()
    if value.lower() in {"nan", "none", "null"}:
        return ""
    return re.sub(r"\s+", " ", value)


def normalize_company(value):
    value = clean(value).upper()
    value = value.replace("&", " AND ")
    value = re.sub(r"[^A-Z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def main():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(f"Research file not found: {INPUT_FILE}")

    print("Reading research workbook...")

    summary = pd.read_excel(
        INPUT_FILE,
        sheet_name="Company Summary",
        dtype=str
    ).fillna("")

    records = pd.read_excel(
        INPUT_FILE,
        sheet_name="Research Records",
        dtype=str
    ).fillna("")

    required_summary = {"Company Name", "Websites Found", "Emails Found", "Phones Found", "Status"}
    required_records = {
        "Company Name", "Field Type", "Extracted Value",
        "Classification", "Source URL", "Status"
    }

    if not required_summary.issubset(summary.columns):
        raise ValueError("Company Summary columns do not match expected format.")

    if not required_records.issubset(records.columns):
        raise ValueError("Research Records columns do not match expected format.")

    summary["company_key"] = summary["Company Name"].map(normalize_company)
    records["company_key"] = records["Company Name"].map(normalize_company)

    summary = summary[summary["company_key"] != ""].drop_duplicates(
        "company_key"
    )

    print("Unique companies:", len(summary))
    print("Research records:", len(records))

    print("Connecting to MongoDB...")
    db = connect_database()

    companies = db[COMPANY_COLLECTION]
    research = db[RESEARCH_COLLECTION]

    # Unique indexes prevent duplicate company profiles and research entries.
    companies.create_index("company_key", unique=True)

    research.create_index(
        [
            ("company_key", 1),
            ("field_type", 1),
            ("extracted_value", 1),
            ("source_url", 1),
        ],
        unique=True
    )

    now = datetime.now(timezone.utc)

    # Count existing research records for each company.
    record_counts = records.groupby("company_key").size().to_dict()

    print("Importing company profiles...")

    company_ops = []

    for _, row in summary.iterrows():

        company_name = clean(row["Company Name"])
        company_key = row["company_key"]

        profile = {
            "company_name": company_name,
            "company_key": company_key,
            "research_status": "Existing research imported - verification pending",
            "verification_status": "Pending admin verification",
            "research_record_count": int(record_counts.get(company_key, 0)),
            "research_summary": {
                "websites_found": clean(row["Websites Found"]),
                "emails_found": clean(row["Emails Found"]),
                "phones_found": clean(row["Phones Found"]),
                "original_status": clean(row["Status"]),
            },
            "profile": {field: "" for field in PROFILE_FIELDS},
            "created_from": "CSR_4425_Bulk_Research.xlsx",
            "updated_at": now,
        }

        company_ops.append(
            UpdateOne(
                {"company_key": company_key},
                {
                    "$setOnInsert": {
                        **profile,
                        "created_at": now,
                    },
                    "$set": {
                        "research_record_count": profile["research_record_count"],
                        "research_summary": profile["research_summary"],
                        "updated_at": now,
                    },
                },
                upsert=True,
            )
        )

    if company_ops:
        result = companies.bulk_write(company_ops, ordered=False)
        print("Company profiles inserted:", result.upserted_count)
        print("Existing profiles updated:", result.modified_count)

    print("Importing individual research records...")

    record_ops = []

    for _, row in records.iterrows():

        company_name = clean(row["Company Name"])
        company_key = row["company_key"]
        extracted_value = clean(row["Extracted Value"])

        if not company_key or not extracted_value:
            continue

        research_doc = {
            "company_name": company_name,
            "company_key": company_key,
            "field_type": clean(row["Field Type"]),
            "extracted_value": extracted_value,
            "classification": clean(row["Classification"]),
            "source_url": clean(row["Source URL"]),
            "status": clean(row["Status"]),
            "verification_status": "Pending admin verification",
            "import_source": "CSR_4425_Bulk_Research.xlsx",
            "updated_at": now,
        }

        record_ops.append(
            UpdateOne(
                {
                    "company_key": company_key,
                    "field_type": research_doc["field_type"],
                    "extracted_value": extracted_value,
                    "source_url": research_doc["source_url"],
                },
                {
                    "$setOnInsert": {
                        **research_doc,
                        "created_at": now,
                    },
                    "$set": {
                        "classification": research_doc["classification"],
                        "status": research_doc["status"],
                        "updated_at": now,
                    },
                },
                upsert=True,
            )
        )

    inserted_records = 0
    updated_records = 0

    # Small batches keep memory and MongoDB requests manageable.
    for start in range(0, len(record_ops), 1000):
        batch = record_ops[start:start + 1000]

        result = research.bulk_write(batch, ordered=False)

        inserted_records += result.upserted_count
        updated_records += result.modified_count

        print(
            f"Research records processed: "
            f"{min(start + len(batch), len(record_ops))}/{len(record_ops)}"
        )

    print("\n========== IMPORT COMPLETED ==========")
    print("Company profiles in database:", companies.count_documents({}))
    print("Research records in database:", research.count_documents({}))
    print("New research records:", inserted_records)
    print("Updated research records:", updated_records)
    print("CSR project records preserved:", db["csr_projects"].count_documents({}))
    print("======================================")


if __name__ == "__main__":
    main()
