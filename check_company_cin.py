from openpyxl import load_workbook
from pathlib import Path

files = [
    "CSR_FINAL_COMBINED_WORKBOOK.xlsx",
    "CSR Details Of Gujarat.xlsx",
    "CSR_All_Research_Combined_Checked.xlsx"
]

for filename in files:
    path = Path(filename)
    if not path.exists():
        continue

    print("\nFILE:", filename)
    wb = load_workbook(path, read_only=True, data_only=True)

    for ws in wb.worksheets:
        headers = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), ())
        matches = [
            str(h) for h in headers
            if h and any(x in str(h).lower() for x in
                          ["cin", "corporate identity", "registration number"])
        ]
        if matches:
            print("SHEET:", ws.title, "| IDENTIFIER COLUMNS:", matches)

    wb.close()
