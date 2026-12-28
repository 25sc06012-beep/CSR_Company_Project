import pandas as pd
from db_connection import connect_database

db = connect_database()

companies = db["csr_projects"].distinct("company_name", {"state": "Gujarat"})
companies = sorted([str(x).strip() for x in companies if x])

df = pd.DataFrame({
    "Company Name": companies,
    "Financial Year": "FY 2023-24",
    "Net Worth (Cr)": "",
    "Annual Turnover (Cr)": "",
    "Net Profit (Cr)": "",
    "CSR Mandatory Status": "Pending Verification",
    "Applicable Criteria": "",
    "Source": "",
    "Verification Status": "Pending"
})

output = "output/CSR_FINANCIAL_RESEARCH_FY2023-24.xlsx"
df.to_excel(output, index=False)

print("SUCCESS")
print("Total Gujarat Companies:", len(df))
print("File Created:", output)
