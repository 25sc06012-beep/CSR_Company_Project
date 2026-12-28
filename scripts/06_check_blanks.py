
import pandas as pd

# Load the CSR Master Excel file
file_path = "data/CSR_Company_Master_Merged.xlsx"
df = pd.read_excel(file_path)

# Treat empty spaces as blank cells
df = df.replace(r"^\s*$", pd.NA, regex=True)

print("CSR Master File Loaded Successfully!")
print("Total Rows:", len(df))
print("Total Columns:", len(df.columns))

# 1. Find blank cells column-wise
blank_counts = df.isna().sum()

column_summary = pd.DataFrame({
    "Column Name": df.columns,
    "Total Blank Cells": blank_counts.values,
    "Total Records": len(df),
    "Blank Percentage": (blank_counts.values / len(df) * 100).round(2)
})

column_summary = column_summary.sort_values(
    by="Total Blank Cells",
    ascending=False
)

# 2. Find rows containing blank cells
row_blank_counts = df.isna().sum(axis=1)

rows_with_blanks = df.loc[row_blank_counts > 0].copy()

rows_with_blanks.insert(
    0, "Excel Row Number", rows_with_blanks.index + 2
)

rows_with_blanks["Total Blank Cells"] = row_blank_counts[
    row_blank_counts > 0
].values

rows_with_blanks["Blank Column Names"] = [
    ", ".join(df.columns[df.iloc[index].isna()])
    for index in rows_with_blanks.index
]

# 3. Save reports
column_summary.to_csv(
    "output/CSR_Blank_Column_Summary.csv",
    index=False
)

rows_with_blanks.to_csv(
    "output/CSR_Rows_With_Blanks.csv",
    index=False
)

# 4. Display results
print("\nBlank Cell Analysis Completed!")
print("Total Blank Cells:", int(blank_counts.sum()))
print("Rows Having Blank Cells:", len(rows_with_blanks))

print("\nColumn-wise Blank Cell Summary:")
print(column_summary.to_string(index=False))

print("\nTwo reports saved in the output folder:")
print("1. CSR_Blank_Column_Summary.csv")
print("2. CSR_Rows_With_Blanks.csv")
