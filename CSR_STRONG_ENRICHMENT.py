"""
CSR MASTER - ONE RUN ENRICHMENT
--------------------------------
Run from: D:\CSR_Company_Project

What it does:
1. Uses the existing 14-column CSR master as the base.
2. Scans CSV/XLSX/XLSM files in the project folder (excluding generated outputs).
3. Adds only unambiguous values from exact company-name matches.
4. Searches the web for companies that still have missing details (DDGS).
5. Uses official company websites for company emails/phones/address clues.
6. Adds a LinkedIn URL to "Email ID" only when a real /in/ profile URL is returned
   and the result text explicitly mentions the company.
7. Preserves the 14 required columns and all original rows.
8. Saves checkpoints and a separate research log.

Install once:
    python -m pip install pandas openpyxl requests beautifulsoup4 ddgs

Run:
    cd D:\CSR_Company_Project
    python CSR_STRONG_ENRICHMENT.py
"""

from __future__ import annotations

import os
import re
import time
import json
import logging
from pathlib import Path
from urllib.parse import urlparse, urljoin

import pandas as pd
import requests
from bs4 import BeautifulSoup

try:
    from ddgs import DDGS
except Exception:
    DDGS = None


# ---------------------------- SETTINGS ---------------------------------

PROJECT_DIR = Path(r"D:\CSR_Company_Project")
INPUT_FILE = PROJECT_DIR / "CSR_MCA_ORIGINAL_14_COLUMNS_ENRICHED.xlsx"
OUTPUT_FILE = PROJECT_DIR / "CSR_MASTER_14_COLUMNS_FINAL.xlsx"
CHECKPOINT_FILE = PROJECT_DIR / "output" / "CSR_ENRICHMENT_CHECKPOINT.xlsx"
LOG_FILE = PROJECT_DIR / "output" / "CSR_ENRICHMENT_LOG.csv"

# All 4,425 unique companies can be processed in one run.
# If search provider rate-limits, the script pauses and keeps checkpoints.
MAX_WEB_COMPANIES = 4425
SEARCH_DELAY_SECONDS = 1.2
REQUEST_TIMEOUT = 12
MAX_PAGES_PER_SITE = 6
SAVE_EVERY_COMPANIES = 25

REQUIRED_COLUMNS = [
    "Sr. No.",
    "Name of CSR Company",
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
    "Remarks",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/125.0 Safari/537.36"
    )
}

# Header aliases used to recognize columns in your previously supplied files.
ALIASES = {
    "company": [
        "Name of CSR Company", "Company Name", "Company", "Name",
        "Company Legal Name", "Name of Company"
    ],
    "contact": [
        "CSR contact person name", "Contact Person Name",
        "CSR Head or Contact Person Name", "Contact Person",
        "CSR Contact Person", "Name of Contact Person"
    ],
    "mobile": [
        "CSR mobile NO", "Mobile No", "Mobile Number", "Contact Mobile",
        "CSR Mobile Number", "Contact Person Mobile"
    ],
    "contact_email": [
        "Email ID", "CSR Email", "CSR Email ID", "Contact Email",
        "Contact Person Email", "CSR Contact Email"
    ],
    "company_email": [
        "Company email ID", "Company Email", "Official Email",
        "General Email", "Company Email ID"
    ],
    "sector": [
        "CSR is funded in which sector", "CSR Sector",
        "Development Sector", "CSR Development Sector"
    ],
    "sdg": [
        "SDGs catered", "SDG", "SDGs", "Company Declared SDGs",
        "Declared SDGs"
    ],
    "landline": [
        "Company landline No.", "Landline", "Landline No",
        "Telephone", "Office Phone", "Company Phone"
    ],
    "website": [
        "Company Website address", "Website", "Company Website",
        "Website URL", "Official Website"
    ],
    "location": [
        "HO Location", "Head Office Location", "Headquarters Location",
        "Corporate Office Location"
    ],
    "address": [
        "HO Address", "Head Office Address", "Registered Office Address",
        "Corporate Office Address", "Headquarters Address"
    ],
    "remarks": ["Remarks", "Research Remarks", "Notes", "Verification Remarks"],
    "status": [
        "Research Status", "Verification Status", "Status",
        "Data Status", "Review Status", "Source Status"
    ],
    "source": [
        "Research Source URL", "Source URL", "Website URL",
        "Source", "Reference URL"
    ],
}

BAD_STATUS_WORDS = [
    "needs source verification", "candidate -", "candidate",
    "needs verification", "verify legal identity", "verification required",
    "further research needed", "do not copy", "not verified",
    "unverified", "conflict", "mismatch", "placeholder",
    "indicative mapping", "inferred", "automated triage"
]

EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?(?:\(?0?\d{2,4}\)?[\s-]?)?\d{6,8}(?!\d)")
URL_RE = re.compile(r"https?://[^\s<>'\"]+", re.I)


# ---------------------------- HELPERS ----------------------------------

def clean(value):
    if pd.isna(value):
        return ""
    s = str(value).strip()
    if s.lower() in {"nan", "none", "null", "na", "n/a", "-", "--", "not available"}:
        return ""
    return re.sub(r"\s+", " ", s)


def norm_header(value):
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())


def norm_company(value):
    s = clean(value).upper()
    s = s.replace("&", " AND ")
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def is_bad_status(status, remarks=""):
    text = (clean(status) + " " + clean(remarks)).lower()
    return any(word in text for word in BAD_STATUS_WORDS)


def valid_email(value):
    value = clean(value)
    return bool(EMAIL_RE.fullmatch(value))


def valid_url(value):
    value = clean(value)
    if not value:
        return ""
    if not value.lower().startswith(("http://", "https://")):
        value = "https://" + value
    try:
        host = urlparse(value).netloc.lower()
        if "." not in host or " " in host:
            return ""
        return value.rstrip(".,;)")
    except Exception:
        return ""


def find_col(df, aliases):
    # Exact normalized header matching only. This prevents "Email ID"
    # from accidentally matching "Company email ID".
    lookup = {norm_header(c): c for c in df.columns}
    for alias in aliases:
        key = norm_header(alias)
        if key in lookup:
            return lookup[key]
    return None


def safe_value(field, value, remarks=""):
    value = clean(value)
    if not value:
        return ""
    low = value.lower()

    if any(x in low for x in ["not found", "not available", "unknown", "tbd", "to be updated"]):
        return ""
    if field in {"contact_email", "company_email"}:
        # A LinkedIn URL is allowed only in contact Email ID, never in company email.
        if field == "contact_email" and "linkedin.com/in/" in low:
            return value if valid_url(value) else ""
        return value if valid_email(value) else ""
    if field == "website":
        return valid_url(value)
    if field == "sdg":
        if any(x in (low + " " + clean(remarks).lower()) for x in ["indicative", "inferred", "mapped from sector", "not company declared"]):
            return ""
    if field == "mobile":
        digits = re.sub(r"\D", "", value)
        if len(digits) < 10 or len(digits) > 13:
            return ""
    return value


def read_table(path, sheet_name=0):
    try:
        if path.suffix.lower() == ".csv":
            try:
                return pd.read_csv(path, dtype=str, encoding="utf-8-sig", low_memory=False)
            except UnicodeDecodeError:
                return pd.read_csv(path, dtype=str, encoding="latin1", low_memory=False)
        return pd.read_excel(path, sheet_name=sheet_name, dtype=str)
    except Exception as exc:
        logging.warning("Could not read %s [%s]: %s", path.name, sheet_name, exc)
        return None


def candidate_files():
    excluded_names = {
        INPUT_FILE.name.lower(), OUTPUT_FILE.name.lower(),
        CHECKPOINT_FILE.name.lower()
    }
    result = []
    for path in PROJECT_DIR.rglob("*"):
        if not path.is_file():
            continue
        if path.name.startswith("~$") or path.name.lower() in excluded_names:
            continue
        if any(part.lower() in {"venv", ".venv", "__pycache__", ".git"} for part in path.parts):
            continue
        if path.suffix.lower() in {".csv", ".xlsx", ".xlsm"}:
            # Ignore this script's output/log/checkpoint files.
            if "CSR_ENRICHMENT" in path.name.upper() or "FINAL" in path.name.upper():
                continue
            result.append(path)
    return result


def extract_source_candidates():
    """Return field -> company key -> list of distinct candidate values."""
    collected = {k: {} for k in [
        "contact", "mobile", "contact_email", "company_email",
        "landline", "website", "location", "address", "sdg", "remarks"
    ]}
    source_count = 0

    for path in candidate_files():
        if path.resolve() == INPUT_FILE.resolve():
            continue
        if path.suffix.lower() == ".csv":
            sheets = [0]
        else:
            try:
                sheets = pd.ExcelFile(path).sheet_names
            except Exception:
                continue

        for sheet in sheets:
            df = read_table(path, sheet)
            if df is None or df.empty:
                continue

            company_col = find_col(df, ALIASES["company"])
            if not company_col:
                continue

            cols = {key: find_col(df, aliases) for key, aliases in ALIASES.items()}
            source_count += len(df)

            for _, row in df.iterrows():
                company_key = norm_company(row.get(company_col, ""))
                if not company_key:
                    continue

                status = row.get(cols["status"], "") if cols["status"] else ""
                remarks = row.get(cols["remarks"], "") if cols["remarks"] else ""
                if is_bad_status(status, remarks):
                    continue

                for field in collected:
                    col = cols.get(field)
                    if not col:
                        continue
                    value = safe_value(field, row.get(col, ""), remarks)
                    if not value:
                        continue
                    bucket = collected[field].setdefault(company_key, set())
                    bucket.add(value)

    logging.info("Scanned source rows: %s", source_count)
    return collected


def one_unambiguous_value(values):
    if not values:
        return ""
    cleaned = sorted({clean(v) for v in values if clean(v)})
    return cleaned[0] if len(cleaned) == 1 else ""


def domain_of(url):
    try:
        host = urlparse(url).netloc.lower()
        return host[4:] if host.startswith("www.") else host
    except Exception:
        return ""


def search_web(query, max_results=6):
    if DDGS is None:
        return []
    try:
        with DDGS() as ddgs:
            return list(ddgs.text(query, max_results=max_results))
    except Exception as exc:
        logging.warning("Search error for %s: %s", query, exc)
        return []


def official_candidate(results, company_name):
    """Pick a likely official domain; reject social, directories and news sites."""
    company_tokens = [t for t in norm_company(company_name).split() if len(t) > 3]
    blocked = [
        "linkedin.com", "facebook.com", "instagram.com", "youtube.com",
        "wikipedia.org", "zaubacorp.com", "tofler.in", "thecompanycheck.com",
        "justdial.com", "indiamart.com", "screener.in", "moneycontrol.com",
        "economictimes.com", "bloomberg.com", "reuters.com"
    ]
    scored = []
    for item in results:
        href = clean(item.get("href") or item.get("url"))
        title = clean(item.get("title"))
        body = clean(item.get("body") or item.get("snippet"))
        if not href.startswith(("http://", "https://")):
            continue
        host = domain_of(href)
        if not host or any(b in host for b in blocked):
            continue
        text = (title + " " + body).lower()
        score = sum(2 for t in company_tokens if t.lower() in text)
        if title:
            score += sum(1 for t in company_tokens if t.lower() in title.lower())
        if score:
            scored.append((score, href))
    if not scored:
        return ""
    scored.sort(reverse=True)
    return scored[0][1]


def fetch_site_pages(base_url):
    """Fetch homepage and a few likely contact/about pages on the same domain."""
    base_url = valid_url(base_url)
    if not base_url:
        return []
    root = f"{urlparse(base_url).scheme}://{urlparse(base_url).netloc}"
    paths = [
        base_url, urljoin(root, "/contact"),
        urljoin(root, "/contact-us"), urljoin(root, "/about-us"),
        urljoin(root, "/about"), urljoin(root, "/corporate-information"),
        urljoin(root, "/investor-relations")
    ]
    pages, seen = [], set()
    for url in paths:
        if url in seen or len(pages) >= MAX_PAGES_PER_SITE:
            continue
        seen.add(url)
        try:
            response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
            if response.status_code >= 400:
                continue
            soup = BeautifulSoup(response.text, "html.parser")
            for tag in soup(["script", "style", "noscript", "svg"]):
                tag.decompose()
            text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
            links = [(a.get_text(" ", strip=True), a.get("href", "")) for a in soup.find_all("a", href=True)]
            pages.append({
                "url": response.url,
                "text": text[:250000],
                "html": response.text[:500000],
                "links": links
            })
        except Exception:
            continue
    return pages


def extract_emails_from_pages(pages, official_domain):
    found = set()
    domain = official_domain.lower().replace("www.", "")
    for page in pages:
        for email in EMAIL_RE.findall(page["text"] + " " + page["html"]):
            email = email.strip(".,;:()[]{}<>").lower()
            email_domain = email.split("@")[-1]
            if email_domain == domain or email_domain.endswith("." + domain):
                found.add(email)
    return sorted(found)


def extract_phones_from_pages(pages):
    found = set()
    for page in pages:
        for phone in PHONE_RE.findall(page["text"]):
            digits = re.sub(r"\D", "", phone)
            if 10 <= len(digits) <= 13:
                found.add(phone.strip())
    return sorted(found)


def extract_office_address(pages):
    """Conservative: return a short text fragment only near explicit office labels."""
    labels = [
        "registered office", "corporate office", "head office",
        "corporate headquarters", "headquarters"
    ]
    for page in pages:
        text = page["text"]
        low = text.lower()
        for label in labels:
            pos = low.find(label)
            if pos >= 0:
                fragment = text[pos:pos + 420].strip(" :-|")
                fragment = re.sub(r"\s+", " ", fragment)
                if len(fragment) >= 35:
                    return fragment[:350]
    return ""


def find_linkedin_profile(results, company_name):
    """Accept only a real LinkedIn person profile URL with company named in result text."""
    company_tokens = [t.lower() for t in norm_company(company_name).split() if len(t) > 3]
    for item in results:
        href = clean(item.get("href") or item.get("url"))
        title = clean(item.get("title"))
        body = clean(item.get("body") or item.get("snippet"))
        if "linkedin.com/in/" not in href.lower():
            continue
        evidence = (title + " " + body).lower()
        if company_tokens and any(token in evidence for token in company_tokens):
            return href.split("?")[0]
    return ""


def research_company(company_name):
    """Search once for company website; extract conservative details from official pages."""
    result = {
        "website": "", "company_email": "", "landline": "",
        "location": "", "address": "", "contact_email": "",
        "contact": "", "mobile": "", "remarks": ""
    }

    query = f'"{company_name}" official website contact address email India'
    results = search_web(query, max_results=7)
    if not results:
        result["remarks"] = "Online search returned no usable results."
        return result

    website = official_candidate(results, company_name)
    result["website"] = website

    if website:
        pages = fetch_site_pages(website)
        domain = domain_of(website)
        emails = extract_emails_from_pages(pages, domain)
        phones = extract_phones_from_pages(pages)
        address = extract_office_address(pages)

        if emails:
            # Prefer common official mailbox names.
            preferred = ["info@", "contact@", "enquiry@", "enquiries@", "office@", "admin@"]
            emails.sort(key=lambda e: (0 if any(e.startswith(p) for p in preferred) else 1, e))
            result["company_email"] = emails[0]

        if phones:
            result["landline"] = phones[0]

        if address:
            result["address"] = address

        # Do not infer a CSR-specific contact/mobile from a general website phone.
        result["remarks"] = "Official website candidate found; contact details extracted from same domain. Verify before external use."

    # LinkedIn is used only as a fallback for the contact Email ID field.
    # It is independent of the general company email field.
    if not result["contact_email"]:
        linkedin_results = search_web(
            f'"{company_name}" employee manager director LinkedIn profile',
            max_results=8
        )
        profile = find_linkedin_profile(linkedin_results, company_name)
        if profile:
            result["contact_email"] = "LinkedIn URL: " + profile

    return result


# ---------------------------- MAIN -------------------------------------

def main():
    (PROJECT_DIR / "output").mkdir(parents=True, exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(PROJECT_DIR / "output" / "CSR_ENRICHMENT_RUN.log", encoding="utf-8"),
            logging.StreamHandler()
        ]
    )

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Base file not found: {INPUT_FILE}\n"
            "Put CSR_MCA_ORIGINAL_14_COLUMNS_ENRICHED.xlsx in D:\\CSR_Company_Project."
        )

    logging.info("Reading base master: %s", INPUT_FILE)
    df = pd.read_excel(INPUT_FILE, dtype=str)
    df.columns = [clean(c) for c in df.columns]

    # Ensure required columns exist, but do not add any extra columns.
    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            df[col] = ""

    df = df[REQUIRED_COLUMNS].copy()
    df = df.fillna("")

    if "Name of CSR Company" not in df.columns:
        raise ValueError("Name of CSR Company column missing.")

    # Read existing source files and merge exact-name, unambiguous values.
    logging.info("Scanning all project CSV/Excel source files...")
    candidates = extract_source_candidates()

    field_to_column = {
        "contact": "CSR contact person name",
        "mobile": "CSR mobile NO",
        "contact_email": "Email ID",
        "company_email": "Company email ID",
        "landline": "Company landline No.",
        "website": "Company Website address",
        "location": "HO Location",
        "address": "HO Address",
        "sdg": "SDGs catered",
        "remarks": "Remarks",
    }

    # Apply only if current cell is blank and there is exactly one distinct candidate.
    for field, target_col in field_to_column.items():
        if field not in candidates:
            continue
        for idx, row in df.iterrows():
            if clean(row[target_col]):
                continue
            key = norm_company(row["Name of CSR Company"])
            value = one_unambiguous_value(candidates[field].get(key, set()))
            if value:
                df.at[idx, target_col] = value

    # Do not replace MCA sector or amount columns with unrelated source values.
    # Online research for companies that still have missing business/contact fields.
    company_keys = df["Name of CSR Company"].map(norm_company)
    unique_companies = (
        df.assign(_key=company_keys)
          .drop_duplicates("_key")
          .loc[lambda x: x["_key"] != "", ["_key", "Name of CSR Company"]]
    )

    # If checkpoint exists, reuse completed research so reruns can continue safely.
    completed = {}
    if CHECKPOINT_FILE.exists():
        try:
            old = pd.read_excel(CHECKPOINT_FILE, dtype=str).fillna("")
            for _, r in old.iterrows():
                k = norm_company(r.get("Name of CSR Company", ""))
                if k:
                    completed[k] = r.to_dict()
            logging.info("Loaded %d checkpoint company records.", len(completed))
        except Exception as exc:
            logging.warning("Could not load checkpoint: %s", exc)

    research_rows = []
    searched = 0
    for _, company_row in unique_companies.iterrows():
        key = company_row["_key"]
        name = clean(company_row["Name of CSR Company"])

        # Determine if any of the fields this script can research remain blank.
        row_indices = df.index[company_keys == key].tolist()
        if not row_indices:
            continue
        first = df.loc[row_indices[0]]

        missing = any(not clean(first[c]) for c in [
            "Company email ID", "Company Website address",
            "Company landline No.", "HO Location", "HO Address"
        ])
        missing_contact_fallback = not clean(first["Email ID"])
        if not missing and not missing_contact_fallback:
            continue

        if key in completed:
            result = completed[key]
        else:
            if searched >= MAX_WEB_COMPANIES:
                break
            logging.info("Web research %d: %s", searched + 1, name)
            result = research_company(name)
            result["Name of CSR Company"] = name
            completed[key] = result
            searched += 1
            time.sleep(SEARCH_DELAY_SECONDS)

        # Add only fields with an empty destination.
        mapping = {
            "website": "Company Website address",
            "company_email": "Company email ID",
            "landline": "Company landline No.",
            "location": "HO Location",
            "address": "HO Address",
            "contact_email": "Email ID",
            "contact": "CSR contact person name",
            "mobile": "CSR mobile NO",
            "remarks": "Remarks",
        }
        for idx in row_indices:
            for source_field, target_col in mapping.items():
                value = clean(result.get(source_field, ""))
                if not value or clean(df.at[idx, target_col]):
                    continue
                if source_field == "contact_email":
                    if value.startswith("LinkedIn URL:") or valid_email(value):
                        df.at[idx, target_col] = value
                elif source_field == "website":
                    checked = valid_url(value)
                    if checked:
                        df.at[idx, target_col] = checked
                elif source_field == "company_email":
                    if valid_email(value):
                        df.at[idx, target_col] = value
                elif source_field == "mobile":
                    checked = safe_value("mobile", value)
                    if checked:
                        df.at[idx, target_col] = checked
                else:
                    df.at[idx, target_col] = value

        research_rows.append({"Name of CSR Company": name, **result})

        if searched and searched % SAVE_EVERY_COMPANIES == 0:
            pd.DataFrame(list(completed.values())).to_excel(CHECKPOINT_FILE, index=False)
            logging.info("Checkpoint saved after %d web searches.", searched)

    # Final checkpoint and research log.
    if completed:
        pd.DataFrame(list(completed.values())).to_excel(CHECKPOINT_FILE, index=False)

    if research_rows:
        pd.DataFrame(research_rows).to_csv(LOG_FILE, index=False, encoding="utf-8-sig")

    # Final safety: exactly the required 14 columns, same number of rows.
    df = df[REQUIRED_COLUMNS].fillna("")
    df.to_excel(OUTPUT_FILE, index=False, sheet_name="CSR Master")

    # Blank report in terminal and separate CSV.
    blank_report = pd.DataFrame({
        "Column": REQUIRED_COLUMNS,
        "Blank Cells": [int(df[c].map(clean).eq("").sum()) for c in REQUIRED_COLUMNS],
        "Filled Cells": [int(df[c].map(clean).ne("").sum()) for c in REQUIRED_COLUMNS],
    })
    blank_report.to_csv(PROJECT_DIR / "output" / "CSR_FINAL_BLANK_REPORT.csv", index=False, encoding="utf-8-sig")

    print("\n========== CSR ENRICHMENT COMPLETE ==========")
    print("Input rows :", len(pd.read_excel(INPUT_FILE, usecols=[0])))
    print("Output rows:", len(df))
    print("Output cols:", len(df.columns))
    print("Unique companies:", df["Name of CSR Company"].map(norm_company).nunique())
    print("\nBLANK CELLS BY COLUMN:")
    print(blank_report.to_string(index=False))
    print("\nTOTAL BLANK CELLS:", int(blank_report["Blank Cells"].sum()))
    print("\nFINAL FILE:", OUTPUT_FILE)
    print("BLANK REPORT:", PROJECT_DIR / "output" / "CSR_FINAL_BLANK_REPORT.csv")
    print("CHECKPOINT:", CHECKPOINT_FILE)
    print("=============================================")


if __name__ == "__main__":
    main()
