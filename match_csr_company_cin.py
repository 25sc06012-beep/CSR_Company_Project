import pandas as pd
import re
from pathlib import Path

print("Reading CSR company list...")

csr = pd.read_excel(
    "output/CSR_FINANCIAL_RESEARCH_FY2023-24.xlsx"
)

print("Reading MCA master data...")

mca = pd.read_csv(
    "company_master_data_2026-12-22.csv",
    dtype=str,
    low_memory=False
)

def normalize_name(value):
    if pd.isna(value):
        return ""
    value = str(value).upper().strip()
    value = re.sub(r"[^A-Z0-9]", "", value)
    return value

csr["Match Key"] = csr["Company Name"].apply(normalize_name)
mca["Match Key"] = mca["Company Name"].apply(normalize_name)

mca_gujarat = mca[
    mca["Company State"].str.strip().str.upper() == "GUJARAT"
].copy()

mca_gujarat = mca_gujarat.drop_duplicates(
    subset=["Match Key", "CIN"]
)

results = []

for _, row in csr.iterrows():

    key = row["Match Key"]

    matches = mca_gujarat[
        mca_gujarat["Match Key"] == key
    ]

    base = row.drop(labels=["Match Key"]).to_dict()

    if len(matches) == 1:
        m = matches.iloc[0]

        base.update({
            "CIN": m["CIN"],
            "MCA Company Name": m["Company Name"],
            "Company Status": m["Company Status"],
            "Company Address": m["Company Address"],
            "Company Registration Date": m["Company Registration Date"],
            "CIN Match Status": "Exact Match"
        })

    elif len(matches) > 1:
        base.update({
            "CIN": "",
            "MCA Company Name": "",
            "Company Status": "",
            "Company Address": "",
            "Company Registration Date": "",
            "CIN Match Status": "Multiple Matches - Review"
        })

    else:
        base.update({
            "CIN": "",
            "MCA Company Name": "",
            "Company Status": "",
            "Company Address": "",
            "Company Registration Date": "",
            "CIN Match Status": "Not Matched"
        })

    results.append(base)

result_df = pd.DataFrame(results)

output = "output/CSR_COMPANY_CIN_MATCHED.xlsx"

with pd.ExcelWriter(output, engine="openpyxl") as writer:
    result_df.to_excel(writer, sheet_name="CIN Matching", index=False)

    result_df[
        result_df["CIN Match Status"] == "Not Matched"
    ].to_excel(writer, sheet_name="Not Matched", index=False)

    result_df[
        result_df["CIN Match Status"] == "Multiple Matches - Review"
    ].to_excel(writer, sheet_name="Multiple Matches", index=False)

print("\n========== MATCHING SUMMARY ==========")
print("Total CSR Companies:", len(result_df))
print("Exact Matches:", (result_df["CIN Match Status"] == "Exact Match").sum())
print("Not Matched:", (result_df["CIN Match Status"] == "Not Matched").sum())
print("Multiple Matches:", (result_df["CIN Match Status"] == "Multiple Matches - Review").sum())
print("\nOutput:", output)
print("Original files and MongoDB records unchanged.")
