import os
import re
import time
import pandas as pd
import requests

from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urlparse, urljoin

# ---------------- FILE SETTINGS ----------------

INPUT_FILE = "output/CSR_Companies_No_Details.csv"

OUTPUT_DIR = "output"
RECORDS_FILE = f"{OUTPUT_DIR}/CSR_100_Pilot_Research_Records.csv"
SUMMARY_FILE = f"{OUTPUT_DIR}/CSR_100_Pilot_Summary.csv"
FINAL_FILE = f"{OUTPUT_DIR}/CSR_100_Pilot_Research.xlsx"

TOTAL_PILOT = 100
TIMEOUT = 15
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
}

BLOCKED_DOMAINS = [
    "wikipedia.org", "linkedin.com", "facebook.com",
    "instagram.com", "youtube.com", "justdial.com",
    "zaubacorp.com", "companydetails.in", "thecompanycheck.com",
    "easyleadz.com", "tofler.in", "indiamart.com"
]

os.makedirs(OUTPUT_DIR, exist_ok=True)


# ---------------- GENERAL HELPERS ----------------

def clean_text(value):
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value)).strip()


def is_blocked(url):
    domain = urlparse(url).netloc.lower()
    return any(x in domain for x in BLOCKED_DOMAINS)


def add_record(rows, company, field, value, classification, source, evidence=""):
    value = clean_text(value)

    if not value:
        return

    rows.append({
        "Company Name": company,
        "Field Type": field,
        "Extracted Value": value,
        "Classification": classification,
        "Source URL": source,
        "Evidence": clean_text(evidence)[:1000],
        "Status": "Candidate - verify before use"
    })


def save_rows(rows, filename):
    if not rows:
        return

    df = pd.DataFrame(rows)

    if os.path.exists(filename):
        df.to_csv(
            filename,
            mode="a",
            header=False,
            index=False,
            encoding="utf-8-sig"
        )
    else:
        df.to_csv(
            filename,
            index=False,
            encoding="utf-8-sig"
        )


# ---------------- SEARCH ----------------

def search_web(query, max_results=5):
    results = []

    try:
        with DDGS() as ddgs:
            items = ddgs.text(query, max_results=max_results)

            for item in items:
                url = item.get("href", "")
                title = clean_text(item.get("title", ""))
                snippet = clean_text(
                    item.get("body", item.get("snippet", ""))
                )

                if not url.startswith("http"):
                    continue

                if is_blocked(url):
                    continue

                results.append({
                    "url": url,
                    "title": title,
                    "snippet": snippet
                })

    except Exception as error:
        print("Search issue:", str(error)[:180])

    return results


# ---------------- WEBSITE EXTRACTION ----------------

def extract_website(url, company):
    rows = []
    contact_pages = []

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=TIMEOUT
        )

        if response.status_code != 200:
            return rows, contact_pages

        if "text/html" not in response.headers.get(
            "Content-Type", ""
        ).lower():
            return rows, contact_pages

        soup = BeautifulSoup(response.text, "html.parser")
        page_text = soup.get_text(" ", strip=True)

        # Emails
        emails = set(
            re.findall(
                r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
                response.text
            )
        )

        for link in soup.find_all("a", href=True):
            href = link["href"].strip()

            if href.lower().startswith("mailto:"):
                emails.add(href[7:].split("?")[0].lower())

            link_text = clean_text(
                link.get_text(" ", strip=True)
            ).lower()

            if any(word in link_text or word in href.lower()
                   for word in [
                       "contact", "about", "leadership",
                       "management", "team", "csr",
                       "sustainability", "investor"
                   ]):

                page_url = urljoin(url, href)

                if (
                    page_url.startswith("http")
                    and urlparse(page_url).netloc.lower()
                    == urlparse(url).netloc.lower()
                ):
                    contact_pages.append(page_url)

        for email in emails:
            email = email.strip(".,;:()[]{}<>").lower()

            if not re.fullmatch(
                r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}",
                email
            ):
                continue

            if any(word in email for word in [
                "csr", "sustainability", "esg"
            ]):
                category = "Possible CSR email - verify"
            elif any(word in email for word in [
                "investor", "secretarial", "compliance"
            ]):
                category = "Investor / compliance email - not automatically CSR"
            else:
                category = "General company email - not CSR verified"

            add_record(
                rows, company, "Email", email,
                category, url, "Email extracted from website HTML"
            )

        # Indian mobile and landline candidates
        phone_pattern = (
            r"(?<!\d)(?:\+91[\s.-]?)?[6-9]\d{4}[\s.-]?\d{5}(?!\d)|"
            r"(?<!\d)(?:\+91[\s.-]?)?0\d{2,4}[\s.-]?\d{6,8}(?!\d)"
        )

        for phone in set(re.findall(phone_pattern, page_text)):
            digits = re.sub(r"\D", "", phone)

            if len(digits) >= 10:
                add_record(
                    rows, company, "Phone", phone,
                    "Company phone candidate - mobile/landline not confirmed",
                    url, "Phone extracted from website text"
                )

        # Address-related text snippets
        address_words = [
            "registered office", "corporate office",
            "head office", "headquarters",
            "registered address", "corporate address"
        ]

        for word in address_words:
            match = re.search(
                word + r"[\s:,-]{0,15}(.{15,220})",
                page_text,
                re.IGNORECASE
            )

            if match:
                add_record(
                    rows, company, "Address Candidate",
                    match.group(0),
                    "Possible office address - verify",
                    url, "Text found near office-address heading"
                )

        # CSR amount candidates
        amount_pattern = (
            r"(?:₹|Rs\.?\s*)[\s\d,]+(?:\.\d+)?\s*"
            r"(?:crore|cr|lakh|lac|million|billion)?"
        )

        for match in re.finditer(amount_pattern, page_text, re.I):
            start = max(0, match.start() - 100)
            end = min(len(page_text), match.end() + 100)
            context = page_text[start:end]

            if re.search(r"CSR|corporate social responsibility", context, re.I):
                add_record(
                    rows, company, "CSR Amount Candidate",
                    match.group(0),
                    "Possible CSR amount - financial year and context need verification",
                    url, context
                )

    except Exception as error:
        print("Website issue:", str(error)[:150])

    return rows, list(dict.fromkeys(contact_pages))


# ---------------- COMPANY RESEARCH ----------------

def research_company(company):
    rows = []

    queries = [
        f'"{company}" official website contact',
        f'"{company}" management director company secretary',
        f'"{company}" CSR annual report amount spent',
        f'"{company}" CSR contact email phone',
        f'"{company}" registered office corporate office address'
    ]

    search_results = []

    for query in queries:
        print("  Searching:", query)

        results = search_web(query, max_results=5)
        search_results.extend(results)

        time.sleep(1)

    # Remove duplicate URLs
    unique_results = {}
    for result in search_results:
        unique_results.setdefault(result["url"], result)

    search_results = list(unique_results.values())

    visited_domains = set()
    website_count = 0
    email_count = 0
    phone_count = 0

    for result in search_results:
        url = result["url"]
        domain = urlparse(url).netloc.lower().replace("www.", "")

        # Save search result evidence
        evidence = result["title"] + " | " + result["snippet"]

        add_record(
            rows, company, "Search Evidence",
            result["title"] or result["snippet"],
            "Search result - legal identity and accuracy pending",
            url, evidence
        )

        # Save possible CSR/SDG/sector evidence
        snippet = result["snippet"]

        if re.search(r"\bCSR\b|corporate social responsibility", snippet, re.I):
            add_record(
                rows, company, "CSR Evidence",
                snippet,
                "CSR-related search evidence - verify against report",
                url, evidence
            )

        if re.search(r"\bSDG[s]?\b|sustainable development goal", snippet, re.I):
            add_record(
                rows, company, "SDG Evidence",
                snippet,
                "Possible SDG evidence - verify",
                url, evidence
            )

        if domain not in visited_domains and website_count < 3:
            visited_domains.add(domain)
            website_count += 1

            add_record(
                rows, company, "Website",
                f"https://{domain}",
                "Potential company website - legal entity match pending",
                url, evidence
            )

            page_rows, contact_pages = extract_website(url, company)
            rows.extend(page_rows)

            for contact_url in contact_pages[:2]:
                contact_rows, _ = extract_website(contact_url, company)
                rows.extend(contact_rows)

            time.sleep(0.5)

    # Count extracted records
    email_count = sum(r["Field Type"] == "Email" for r in rows)
    phone_count = sum(r["Field Type"] == "Phone" for r in rows)

    # Remove duplicate records
    unique_rows = {}

    for row in rows:
        key = (
            row["Field Type"],
            row["Extracted Value"].lower(),
            row["Source URL"]
        )
        unique_rows[key] = row

    return list(unique_rows.values()), website_count, email_count, phone_count


# ---------------- MAIN ----------------

def main():
    companies_df = pd.read_csv(INPUT_FILE, dtype=str)

    companies = (
        companies_df["Company Name"]
        .dropna()
        .str.strip()
    )

    companies = companies[companies != ""].drop_duplicates().head(TOTAL_PILOT)

    completed = set()

    if os.path.exists(SUMMARY_FILE):
        old_summary = pd.read_csv(SUMMARY_FILE, dtype=str)
        if "Company Name" in old_summary.columns:
            completed = set(old_summary["Company Name"].dropna().str.strip())

    print("\nTOTAL PILOT COMPANIES:", len(companies))
    print("ALREADY COMPLETED:", len(completed))
    print("REMAINING:", len(companies) - len(completed))

    for number, company in enumerate(companies, start=1):

        if company in completed:
            continue

        print("\n" + "=" * 65)
        print(f"[{number}/{len(companies)}] RESEARCHING: {company}")
        print("=" * 65)

        try:
            rows, websites, emails, phones = research_company(company)

            save_rows(rows, RECORDS_FILE)

            summary_row = [{
                "Company Name": company,
                "Websites Found": websites,
                "Emails Found": emails,
                "Phones Found": phones,
                "Research Records": len(rows),
                "Status": "Research completed - verification required"
                if rows else "No usable search results"
            }]

            save_rows(summary_row, SUMMARY_FILE)

            print(
                "Websites:", websites,
                "| Emails:", emails,
                "| Phones:", phones,
                "| Records:", len(rows)
            )

        except Exception as error:
            print("Company research failed:", str(error)[:200])

            save_rows([{
                "Company Name": company,
                "Websites Found": 0,
                "Emails Found": 0,
                "Phones Found": 0,
                "Research Records": 0,
                "Status": "Research error - retry required"
            }], SUMMARY_FILE)

        time.sleep(1)

    # Build final Excel
    if os.path.exists(SUMMARY_FILE):
        summary = pd.read_csv(SUMMARY_FILE, dtype=str)

        records = (
            pd.read_csv(RECORDS_FILE, dtype=str)
            if os.path.exists(RECORDS_FILE)
            else pd.DataFrame()
        )

        with pd.ExcelWriter(FINAL_FILE, engine="openpyxl") as writer:
            summary.to_excel(
                writer, sheet_name="Company Summary", index=False
            )
            records.to_excel(
                writer, sheet_name="Research Records", index=False
            )

        print("\nPILOT RESEARCH FINISHED!")
        print("SUMMARY:", SUMMARY_FILE)
        print("RECORDS:", RECORDS_FILE)
        print("EXCEL:", FINAL_FILE)
        print("COMPANIES IN SUMMARY:", len(summary))


if __name__ == "__main__":
    main()