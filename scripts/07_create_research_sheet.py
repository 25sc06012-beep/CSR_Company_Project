
import pandas as pd

# Load the unique company list
input_file = "output/CSR_Unique_Companies.csv"
df = pd.read_csv(input_file)

# Create research columns
df["CSR Contact Person Name"] = ""
df["CSR Mobile Number"] = ""
df["Email ID"] = ""
df["Company Email ID"] = ""
df["Company Landline Number"] = ""
df["Company Website"] = ""
df["HO Location"] = ""
df["HO Address"] = ""
df["Remarks"] = ""

# Save the research sheet
output_file = "output/CSR_Company_Research_Sheet.xlsx"

df.to_excel(output_file, index=False)

print("CSR Research Sheet Created Successfully!")
print("Total Companies:", len(df))
print("Total Columns:", len(df.columns))
print("Saved File:", output_file)

print("\nFirst 5 Companies:")
print(df.head())
