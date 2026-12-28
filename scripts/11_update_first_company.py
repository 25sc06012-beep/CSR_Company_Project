
import pandas as pd

file_path = "output/CSR_Company_Research_Sheet.xlsx"

# Read Excel and convert all columns to text
df = pd.read_excel(file_path, dtype=str).fillna("")

company_name = "20 MICRONS LIMITED"

mask = (
    df["Company Name"].str.strip().str.upper()
    == company_name
)

if mask.any():

    updates = {
        "Company Email ID": "enquiry@20microns.com",
        "Company Website": "https://www.20microns.com/",
        "HO Location": "Waghodia, Vadodara, Gujarat, India",
        "HO Address": "347, GIDC Industrial Estate, Waghodia - 391760, Dist. Vadodara, Gujarat, India",
        "Remarks": "Official website verified. CSR contact person and mobile number not found on the contact page."
    }

    for column, value in updates.items():
        if df.loc[mask, column].eq("").any():
            df.loc[mask, column] = df.loc[mask, column].replace("", value)

    df.to_excel(file_path, index=False)

    print("20 Microns Limited updated successfully!")

    print("\nUpdated Details:")
    print(df.loc[mask].to_string(index=False))

else:
    print("Company not found in research sheet!")
