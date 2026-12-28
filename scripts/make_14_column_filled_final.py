
import pandas as pd
import re
from collections import defaultdict

INPUT = "CSR_FINAL_COMBINED_WORKBOOK.xlsx"
OUTPUT = "CSR_FINAL_14_COLUMNS_FILLED.xlsx"

# Exact 14 columns required in final workbook
FINAL_COLUMNS = [
    "Sr. No.",
    "Name of CSR Company",
    "CSR contact person name",
    "CSR mobile NO",
    "Email ID",
    "CSR is funded in which sector",
    "SDGs catered",
    "CSR amount spent last year",
    "Company landline No.",
    "Company email ID",
    "Company Website address",
    "HO Location",
    "HO Address",
    "Remarks"
]

def clean(value):
    if pd.isna(value):
        return ""
    value = str(value).strip()
    if value.lower() in ["", "nan", "none", "na", "n/a", "-"]:
        return ""
    return value

def company_key(value):
    value = clean(value).upper()
    return re.sub(r"[^A-Z0-9]", "", value)

def header_key(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())

def get_value(row, columns, aliases):
    lookup = {header_key(c): c for c in columns}
    for alias in aliases:
        col = lookup.get(header_key(alias))
        if col is not None:
            value = clean(row.get(col, ""))
            if value:
                return value
    return ""

def is_mobile(value):
    digits = re.sub(r"\D", "", value)
    return len(digits) == 10 and digits[0] in "6789"

# Read workbook
xls = pd.ExcelFile(INPUT)

master = pd.read_excel(
    INPUT, sheet_name="CSR Master Working", dtype=str
).fillna("")

# Ensure the required columns exist
for col in FINAL_COLUMNS:
    if col not in master.columns:
        master[col] = ""

master = master[FINAL_COLUMNS].copy()

# Store only unique, exact-company-match candidates
candidates = defaultdict(lambda: defaultdict(set))

gujarat_sheets = [
    "Gujarat_Nidhi",
    "Gujarat_Janvi",
    "Gujarat_Hetvi",
    "Gujarat_Roop",
    "Gujarat_Aradhana"
]

field_aliases = {
    "CSR contact person name": [
        "CSR head or contact person name"
    ],
    "CSR mobile NO": [
        "CSR head mobile NO / Company Landline number",
        "CSR head mobile NO/company landline no",
        "CSR head mobile NO/Company Land Line no",
        "Contact person phone no. or Company Land Line no",
        "CSR mobile NO/company landline no"
    ],
    "Email ID": ["Email ID"],
    "CSR is funded in which sector": [
        "CSR is funded in which sector"
    ],
    "SDGs catered": ["SDGs catered"],
    "CSR amount spent last year": [
        "CSR amount spent last year"
    ],
    "Company email ID": ["Company email ID"],
    "Company Website address": [
        "Company Website address"
    ],
    "HO Location": ["HO Location"],
    "HO Address": ["HO Address"],
    "Remarks": ["Remarks"]
}

# Read Gujarat sheets
for sheet in gujarat_sheets:
    if sheet not in xls.sheet_names:
        continue

    df = pd.read_excel(INPUT, sheet_name=sheet, dtype=str).fillna("")

    for _, row in df.iterrows():
        name = get_value(row, df.columns, ["Name of CSR Company"])
        key = company_key(name)

        if not key:
            continue

        for target, aliases in field_aliases.items():
            value = get_value(row, df.columns, aliases)

            # Mixed mobile/landline columns:
            # only accept clearly identifiable Indian mobile numbers.
            if target == "CSR mobile NO":
                if not is_mobile(value):
                    continue

            if value:
                candidates[key][target].add(value)

# Read Source Records for explicit company details
if "Source Records" in xls.sheet_names:
    source = pd.read_excel(
        INPUT, sheet_name="Source Records", dtype=str
    ).fillna("")

    source_mapping = {
        "Company landline No.": ["Company landline No."],
        "Company email ID": ["Company email ID"],
        "Company Website address": ["Company Website address"],
        "HO Location": ["HO Location"],
        "HO Address": ["HO Address"]
    }

    for _, row in source.iterrows():
        name = get_value(
            row, source.columns, ["Name of CSR Company"]
        )
        key = company_key(name)

        if not key:
            continue

        for target, aliases in source_mapping.items():
            value = get_value(row, source.columns, aliases)
            if value:
                candidates[key][target].add(value)

# Fill blank master cells only when exactly one candidate exists
filled = defaultdict(int)
conflicts = defaultdict(int)
unmatched = 0

for index, row in master.iterrows():
    key = company_key(row["Name of CSR Company"])

    if not key:
        continue

    company_candidates = candidates.get(key, {})

    if not company_candidates:
        unmatched += 1
        continue

    for field in FINAL_COLUMNS:
        if field in ["Sr. No.", "Name of CSR Company"]:
            continue

        if clean(row[field]):
            continue

        values = company_candidates.get(field, set())

        if len(values) == 1:
            master.at[index, field] = next(iter(values))
            filled[field] += 1
        elif len(values) > 1:
            conflicts[field] += 1

# Recreate serial numbers
master["Sr. No."] = range(1, len(master) + 1)

# Save ONLY one sheet and exactly 14 columns
with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
    master[FINAL_COLUMNS].to_excel(
        writer, sheet_name="CSR Final Data", index=False
    )

print("\n========== FINAL REPORT ==========")
print("Original master rows:", len(master))
print("Final columns:", len(FINAL_COLUMNS))
print("Unique company candidates:", len(candidates))
print("\nFILLED CELLS:")
for field in FINAL_COLUMNS:
    if filled[field]:
        print(field, ":", filled[field])

print("\nCONFLICTS (not filled):")
for field in FINAL_COLUMNS:
    if conflicts[field]:
        print(field, ":", conflicts[field])

print("\nCompanies without matching source:", unmatched)
print("\nSUCCESS:", OUTPUT)
