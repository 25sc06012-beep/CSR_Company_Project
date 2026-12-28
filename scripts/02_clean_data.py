
import pandas as pd

# Load original MCA data
file_path = "data/Dynamic_CSR_Report_2026-12-14.csv"
df = pd.read_csv(file_path)

# Remove duplicate company names
unique_companies = df["Company Name"].dropna().drop_duplicates()

# Sort company names alphabetically
unique_companies = unique_companies.sort_values()

# Convert into DataFrame
unique_df = pd.DataFrame({
    "Company Name": unique_companies
})

# Save unique company list
unique_df.to_csv(
    "output/CSR_Unique_Companies.csv",
    index=False
)

print("Unique company list created successfully!")
print("Total Unique Companies:", len(unique_df))
print(unique_df.head(10))
