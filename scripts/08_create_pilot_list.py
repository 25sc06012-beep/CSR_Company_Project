
import pandas as pd

# Load unique company list
input_file = "output/CSR_Unique_Companies.csv"
df = pd.read_csv(input_file)

# Select first 5 companies
pilot_df = df.head(5).copy()

# Save pilot company list
output_file = "output/CSR_Pilot_5_Companies.xlsx"
pilot_df.to_excel(output_file, index=False)

print("Pilot Company List Created Successfully!")
print("\nSelected Companies:")
print(pilot_df.to_string(index=False))

print("\nTotal Pilot Companies:", len(pilot_df))
print("Saved File:", output_file)
