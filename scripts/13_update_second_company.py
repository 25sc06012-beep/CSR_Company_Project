
import pandas as pd

file_path = "output/CSR_Company_Research_Sheet.xlsx"

df = pd.read_excel(file_path, dtype=str).fillna("")

company_name = "20 MICRONS NANO MINERALS LIMITED"

mask = (
    df["Company Name"].str.strip().str.upper()
    == company_name
)

if mask.any():

    updates = {
        "Company Email ID": "enquiry@20nano.com",
        "Company Website": "https://www.20nano.com/",
        "Company Landline Number": "02668-262711",
        "HO Location": "Waghodia, Vadodara, Gujarat, India",
        "HO Address": "9-10, GIDC, Waghodia, Vadodara - 391760, Gujarat, India",
        "Remarks": "Details verified from official contact page. CSR contact person and mobile number not found."
    }

    for column, value in updates.items():
        if df.loc[mask, column].eq("").any():
            df.loc[mask, column] = df.loc[mask, column].replace("", value)

    df.to_excel(file_path, index=False)

    print("Second company updated successfully!")
    print("\nUpdated Details:")
    print(df.loc[mask].to_string(index=False))

else:
    print("Company not found in research sheet!")
