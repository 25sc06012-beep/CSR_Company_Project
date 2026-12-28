
import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
OUTPUT.mkdir(exist_ok=True)

SOURCE = ROOT / "CSR_FINAL_COMBINED_WORKBOOK.xlsx"

df = pd.read_excel(
    SOURCE,
    sheet_name="CSR Master Working",
    dtype=str
)

amount_col = "CSR amount spent last year"

columns = [
    "Name of CSR Company",
    "Financial Year",
    "PSU/Non-PSU",
    "CSR State",
    "CSR District",
    "CSR Sub Development Sector",
    amount_col
]

data = df[columns].copy()

for col in columns:
    data[col] = data[col].fillna("").astype(str).str.strip()

# Convert amount into numeric values
data["CSR_Amount_Cr"] = pd.to_numeric(
    data[amount_col],
    errors="coerce"
)

# Keep Gujarat records only
data = data[
    (data["CSR State"].str.casefold() == "gujarat") &
    (data["Name of CSR Company"] != "") &
    (data["CSR District"] != "") &
    (data["CSR_Amount_Cr"].notna())
].copy()

# 1. Activity records
activity_file = OUTPUT / "Gujarat_CSR_Activity_Records.csv"
data.to_csv(activity_file, index=False, encoding="utf-8-sig")

# 2. Company-district aggregation
map_data = (
    data.groupby(
        ["Name of CSR Company", "CSR State", "CSR District"],
        as_index=False
    )
    .agg(
        Activity_Record_Count=("Financial Year", "size"),
        Financial_Years=(
            "Financial Year",
            lambda x: ", ".join(sorted(set(x) - {""}))
        ),
        CSR_Sectors=(
            "CSR Sub Development Sector",
            lambda x: " | ".join(sorted(set(x) - {""}))
        ),
        CSR_Amount_Cr=("CSR_Amount_Cr", "sum")
    )
)

map_file = OUTPUT / "Gujarat_Company_District_Map.csv"
map_data.to_csv(map_file, index=False, encoding="utf-8-sig")

# 3. District summary
total_amount = data["CSR_Amount_Cr"].sum()

district_summary = (
    data.groupby("CSR District")
    .agg(
        Activity_Record_Count=("Financial Year", "size"),
        Company_Count=("Name of CSR Company", "nunique"),
        CSR_Amount_Cr=("CSR_Amount_Cr", "sum")
    )
    .reset_index()
)

district_summary["CSR_Contribution_Percent"] = (
    district_summary["CSR_Amount_Cr"] / total_amount * 100
).round(2)

district_summary = district_summary.sort_values(
    "CSR_Amount_Cr",
    ascending=False
)

district_file = OUTPUT / "Gujarat_District_CSR_Summary.csv"
district_summary.to_csv(
    district_file,
    index=False,
    encoding="utf-8-sig"
)

print("\nGUJARAT CSR MAP DATA PREPARED")
print("Activity records:", len(data))
print("Unique companies:", data["Name of CSR Company"].nunique())
print("Company-district pairs:", len(map_data))
print("Districts in source:", data["CSR District"].nunique())
print("Total CSR amount (Cr.):", round(total_amount, 4))

print("\nTOP 10 DISTRICTS:")
print(district_summary.head(10).to_string(index=False))

print("\nCREATED FILES:")
print(activity_file)
print(map_file)
print(district_file)
