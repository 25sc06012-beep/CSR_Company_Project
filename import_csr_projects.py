
import pandas as pd
from pymongo import UpdateOne
from db_connection import connect_database

# Connect to MongoDB
db = connect_database()
collection = db["csr_projects"]

# Read company-district data
file_path = "output/Gujarat_Company_District_Map.csv"
df = pd.read_csv(file_path, dtype=str).fillna("")

# Read district summary
district_file = "output/Gujarat_District_CSR_Summary.csv"
district_df = pd.read_csv(district_file)

# District contribution lookup
district_lookup = {}

for _, row in district_df.iterrows():
    district_lookup[row["CSR District"]] = {
        "district_company_count": int(row["Company_Count"]),
        "district_csr_amount_cr": float(row["CSR_Amount_Cr"]),
        "district_csr_contribution_percent": float(
            row["CSR_Contribution_Percent"]
        )
    }

operations = []

for _, row in df.iterrows():
    company = row["Name of CSR Company"].strip()
    district = row["CSR District"].strip()

    if not company or not district:
        continue

    district_info = district_lookup.get(district, {})

    document = {
        "company_name": company,
        "state": "Gujarat",
        "district": district,
        "activity_record_count": int(row["Activity_Record_Count"]),
        "financial_years": [
            x.strip()
            for x in row["Financial_Years"].split(",")
            if x.strip()
        ],
        "csr_sectors": [
            x.strip()
            for x in row["CSR_Sectors"].split("|")
            if x.strip()
        ],
        "csr_amount_cr": float(row["CSR_Amount_Cr"]),
        "district_company_count": district_info.get(
            "district_company_count", 0
        ),
        "district_csr_amount_cr": district_info.get(
            "district_csr_amount_cr", 0
        ),
        "district_csr_contribution_percent": district_info.get(
            "district_csr_contribution_percent", 0
        ),
        "source": "MCA CSR Master Working",
        "financial_year": "FY 2024-25",
        "verification_status": "Source data imported - verification pending"
    }

    operations.append(
        UpdateOne(
            {
                "company_name": company,
                "state": "Gujarat",
                "district": district
            },
            {"$set": document},
            upsert=True
        )
    )

# Ensure unique company-district records
collection.create_index(
    [
        ("company_name", 1),
        ("state", 1),
        ("district", 1)
    ],
    unique=True
)

# Update in batches
inserted = 0
updated = 0

for start in range(0, len(operations), 500):
    result = collection.bulk_write(
        operations[start:start + 500],
        ordered=False
    )
    inserted += result.upserted_count
    updated += result.modified_count

print("\nMONGODB CSR MAP UPDATE COMPLETED")
print("New records:", inserted)
print("Updated records:", updated)
print("Total project records:", collection.count_documents({}))

# Verify amount fields
sample = collection.find_one(
    {"state": "Gujarat"},
    {
        "_id": 0,
        "company_name": 1,
        "district": 1,
        "csr_amount_cr": 1,
        "district_csr_amount_cr": 1,
        "district_csr_contribution_percent": 1
    }
)

print("\nSAMPLE UPDATED RECORD:")
print(sample)
