
import pandas as pd

# Load the original MCA CSR data
file_path = "data/Dynamic_CSR_Report_2026-12-14.csv"

df = pd.read_csv(file_path)

# Display basic information
print("CSR Data Loaded Successfully!")
print("Total Rows:", len(df))
print("Total Columns:", len(df.columns))

print("\nColumn Names:")
print(df.columns.tolist())

print("\nFirst 5 Records:")
print(df.head())
