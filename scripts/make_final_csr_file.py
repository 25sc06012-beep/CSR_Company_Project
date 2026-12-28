
from pathlib import Path
import pandas as pd
import re
import sys

BASE = Path(r"D:\CSR_Company_Project")

COMBINED = BASE / "CSR_All_Research_Combined_Checked.xlsx"
QUEUE = BASE / "CSR_Missing_Details_Queue.xlsx"
GUJARAT = BASE / "CSR Details Of Gujarat.xlsx"

OUTPUT = BASE / "CSR_FINAL_COMBINED_WORKBOOK.xlsx"


def normalize(value):
    if pd.isna(value):
        return ""
    value = str(value).strip().casefold()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def safe_sheet_name(name, used):
    name = re.sub(r'[\[\]\*\?/\\:]', "_", str(name))[:31]
    base = name or "Sheet"
    name = base
    i = 1
    while name in used:
        suffix = f"_{i}"
        name = base[:31-len(suffix)] + suffix
        i += 1
    used.add(name)
    return name


def find_company_column(df):
    preferred = [
        "Name of CSR Company",
        "Company Name",
        "CSR Company Name",
        "Name of Company",
        "Company"
    ]

    lookup = {str(c).strip().casefold(): c for c in df.columns}

    for name in preferred:
        if name.casefold() in lookup:
            return lookup[name.casefold()]

    for col in df.columns:
        text = str(col).strip().casefold()
        if "company" in text and ("name" in text or text == "company"):
            return col

    return None


def read_workbook(path):
    if not path.exists():
        raise FileNotFoundError(f"File nahi mili: {path}")
    print("Reading:", path.name)
    return pd.read_excel(path, sheet_name=None, dtype=str)


def main():
    for path in [COMBINED, QUEUE, GUJARAT]:
        if not path.exists():
            print("MISSING FILE:", path.name)
            sys.exit(1)

    combined_sheets = read_workbook(COMBINED)
    queue_sheets = read_workbook(QUEUE)
    gujarat_sheets = read_workbook(GUJARAT)

    # Find the original CSR master
    master_sheet_name = None
    for name, df in combined_sheets.items():
        if "Name of CSR Company" in df.columns:
            master_sheet_name = name
            break

    if master_sheet_name is None:
        print("ERROR: Combined workbook mein CSR Master sheet nahi mili.")
        sys.exit(1)

    master = combined_sheets[master_sheet_name].copy()
    master_company_col = find_company_column(master)

    if master_company_col is None:
        print("ERROR: Master company name column nahi mili.")
        sys.exit(1)

    master["_match_key"] = master[master_company_col].map(normalize)
    master_keys = set(master["_match_key"]) - {""}

    print("\nMASTER ROWS:", len(master))
    print("MASTER SHEET:", master_sheet_name)

    output_sheets = {}
    used_names = set()

    # Preserve every sheet from the combined workbook
    for name, df in combined_sheets.items():
        output_sheets[safe_sheet_name(name, used_names)] = df.copy()

    # Preserve all Missing Details Queue sheets
    for name, df in queue_sheets.items():
        output_sheets[
            safe_sheet_name("Queue_" + name, used_names)
        ] = df.copy()

    # Preserve all Gujarat source sheets
    for name, df in gujarat_sheets.items():
        output_sheets[
            safe_sheet_name("Gujarat_" + name, used_names)
        ] = df.copy()

    # Exact company-name matching for Queue and Gujarat data
    match_reports = []

    for source_label, source_sheets in [
        ("Missing Details Queue", queue_sheets),
        ("Gujarat File", gujarat_sheets)
    ]:
        for sheet_name, df in source_sheets.items():
            company_col = find_company_column(df)

            if company_col is None:
                continue

            review = df.copy()
            review["_match_key"] = review[company_col].map(normalize)

            review["Master Match"] = review["_match_key"].apply(
                lambda x: "Exact Match" if x in master_keys and x else "Needs Review"
            )

            master_name_map = (
                master.drop_duplicates("_match_key")
                .set_index("_match_key")[master_company_col]
                .to_dict()
            )

            review["Matched Master Company"] = review["_match_key"].map(
                master_name_map
            )

            review.insert(0, "Source File", source_label)
            review.insert(1, "Source Sheet", sheet_name)

            match_reports.append(review)

    if match_reports:
        all_matches = pd.concat(match_reports, ignore_index=True, sort=False)
        exact_matches = all_matches[
            all_matches["Master Match"] == "Exact Match"
        ].copy()

        unmatched = all_matches[
            all_matches["Master Match"] == "Needs Review"
        ].copy()
    else:
        exact_matches = pd.DataFrame()
        unmatched = pd.DataFrame()

    output_sheets[
        safe_sheet_name("Exact Match Review", used_names)
    ] = exact_matches

    output_sheets[
        safe_sheet_name("Unmatched Review", used_names)
    ] = unmatched

    # Deduplicate research records, keeping source information
    research_records = None

    for name, df in combined_sheets.items():
        lower_cols = {str(c).strip().casefold(): c for c in df.columns}

        required = ["company name", "field type", "extracted value"]

        if all(x in lower_cols for x in required):
            research_records = df.copy()
            break

    if research_records is not None:
        company_col = find_company_column(research_records)
        field_col = next(
            c for c in research_records.columns
            if str(c).strip().casefold() == "field type"
        )
        value_col = next(
            c for c in research_records.columns
            if str(c).strip().casefold() == "extracted value"
        )

        research_records["_company_key"] = research_records[company_col].map(normalize)
        research_records["_field_key"] = research_records[field_col].map(normalize)
        research_records["_value_key"] = research_records[value_col].map(normalize)

        research_dedup = research_records.drop_duplicates(
            subset=["_company_key", "_field_key", "_value_key"]
        ).copy()

        research_dedup.drop(
            columns=["_company_key", "_field_key", "_value_key"],
            inplace=True
        )

        output_sheets[
            safe_sheet_name("Research Deduplicated", used_names)
        ] = research_dedup

        research_before = len(research_records)
        research_after = len(research_dedup)
    else:
        research_before = 0
        research_after = 0

    # Master missing-field report
    important_fields = [
        "CSR contact person name",
        "CSR mobile NO",
        "Email ID",
        "CSR is funded in which sector",
        "SDGs catered",
        "CSR amount spent last year",
        "Company landline No.",
        "Company email ID",
        "Company Website address",
        "HO Location",
        "HO Address",
        "Remarks"
    ]

    blank_summary = []

    for field in important_fields:
        if field in master.columns:
            blank = (
                master[field].isna()
                | master[field].astype(str).str.strip().isin(
                    ["", "nan", "None"]
                )
            ).sum()

            blank_summary.append({
                "Field": field,
                "Blank Records": int(blank),
                "Filled Records": len(master) - int(blank),
                "Total Records": len(master)
            })

    output_sheets[
        safe_sheet_name("Master Blank Summary", used_names)
    ] = pd.DataFrame(blank_summary)

    # Company-wise missing details queue from master
    fields_present = [f for f in important_fields if f in master.columns]

    missing_mask = pd.Series(False, index=master.index)

    for field in fields_present:
        missing_mask |= (
            master[field].isna()
            | master[field].astype(str).str.strip().isin(
                ["", "nan", "None"]
            )
        )

    missing_queue = master.loc[missing_mask].drop(
        columns=["_match_key"], errors="ignore"
    ).copy()

    output_sheets[
        safe_sheet_name("Master Missing Queue", used_names)
    ] = missing_queue

    # Summary and instructions
    summary = pd.DataFrame([
        ["Original master rows", len(master)],
        ["Queue source sheets", len(queue_sheets)],
        ["Gujarat source sheets", len(gujarat_sheets)],
        ["Exact match review rows", len(exact_matches)],
        ["Unmatched review rows", len(unmatched)],
        ["Research records before deduplication", research_before],
        ["Research records after deduplication", research_after],
        ["Master rows with missing fields", len(missing_queue)]
    ], columns=["Check", "Result"])

    output_sheets[
        safe_sheet_name("Final Summary", used_names)
    ] = summary

    instructions = pd.DataFrame([
        ["Original Master", "Original master sheet preserved."],
        ["Queue sheets", "All missing-details source sheets preserved."],
        ["Gujarat sheets", "All Gujarat source sheets preserved."],
        ["Exact Match Review", "Exact company-name matches for manual verification."],
        ["Unmatched Review", "Names not found in master; check legal entity."],
        ["Research Deduplicated", "Exact duplicate company-field-value candidates removed."],
        ["Master Missing Queue", "Master rows with one or more blank important fields."],
        ["Important", "Candidate details are not automatically confirmed or inserted into master."],
        ["LinkedIn", "Relevant LinkedIn URLs must be labelled as LinkedIn URLs, not emails."]
    ], columns=["Sheet", "Purpose"])

    output_sheets[
        safe_sheet_name("READ ME", used_names)
    ] = instructions

    # Create final workbook
    with pd.ExcelWriter(OUTPUT, engine="openpyxl") as writer:
        for name, df in output_sheets.items():
            df.to_excel(writer, sheet_name=name, index=False)

    # Verify output
    check = pd.ExcelFile(OUTPUT)

    print("\n========== FINAL RESULT ==========")
    print("SUCCESS: Final workbook created.")
    print("FILE:", OUTPUT)
    print("MASTER ROWS PRESERVED:", len(master))
    print("EXACT MATCH REVIEW:", len(exact_matches))
    print("UNMATCHED REVIEW:", len(unmatched))
    print("RESEARCH BEFORE DEDUP:", research_before)
    print("RESEARCH AFTER DEDUP:", research_after)
    print("MASTER MISSING ROWS:", len(missing_queue))
    print("TOTAL SHEETS:", len(check.sheet_names))
    print("FILE SIZE:", OUTPUT.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
