
import os
import re
import time
import pandas as pd
import requests

from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urlparse, urljoin

INPUT_FILE = "output/CSR_Unique_Companies.csv"

RECORDS_FILE = "output/CSR_4425_Research_Checkpoint.csv"
SUMMARY_FILE = "output/CSR_4425_Progress.csv"
FINAL_FILE = "output/CSR_4425_Bulk_Research.xlsx"

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 12

BLOCKED_DOMAINS = [
    "wikipedia.org", "linkedin.com", "facebook.com",
    "instagram.com", "youtube.com", "companydetails.in",
    "zaubacorp.com", "easyleadz.com", "thecompanycheck.com",
    "justdial.com", "indiamart.com", "tofler.in",
    "volza.com", "infobel.com", "dnb.com",
    "mycorporateinfo.com", "instafinancials.com",
    "contactout.com"
]

def is_blocked(url):
    domain = urlparse(url).netloc.lower()
    return any(x in domain for x in BLOCKED_DOMAINS)


def search_company(company):
    results = []
    query = f'"{company}" official website contact'

    try:
        with DDGS() as ddgs:
            items = ddgs.text(query, max_results=6)

            for item in items:
                url = item.get("href", "")

                if not url.startswith("http"):
                    continue

                if is_blocked(url):
                    continue

                domain = urlparse(url).netloc.lower()

                if domain:
                    results.append(url)

    except Exception as error:
        print("Search issue:", str(error)[:150])

    # Keep one URL per domain
    unique = {}
    for url in results:
        domain = urlparse(url).netloc.lower().replace("www.", "")
        unique.setdefault(domain, url)

    return list(unique.values())[:2]


def valid_phone(phone):
    digits = re.sub(r"\D", "", phone)

    if len(digits) == 10 and digits[0] in "6789":
        return True

    if digits.startswith("91") and len(digits) == 12:
        return digits[2] in "6789"

    if digits.startswith("0") and 10 <= len(digits) <= 12:
        return True

    return False


def extract_page(url, company):
    records = []
    contact_pages = []

    try:
        response = requests.get(
            url, headers=HEADERS, timeout=TIMEOUT
        )

        if response.status_code != 200:
            return records, contact_pages

        content_type = response.headers.get(
            "Content-Type", ""
        ).lower()

        if "text/html" not in content_type:
            return records, contact_pages

        soup = BeautifulSoup(response.text, "html.parser")
        text = soup.get_text(" ", strip=True)

        emails = set(
            re.findall(
                r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
                text
            )
        )

        for link in soup.find_all("a", href=True):
            href = link["href"].strip()

            if href.lower().startswith("mailto:"):
                email = href[7:].split("?")[0].lower()
                emails.add(email)

            link_text = link.get_text(" ", strip=True).lower()

            if "contact" in link_text or "contact" in href.lower():
                contact_url = urljoin(url, href)

                if (
                    urlparse(contact_url).netloc.lower()
                    == urlparse(url).netloc.lower()
                    and contact_url.startswith("http")
                ):
                    contact_pages.append(contact_url)

        for email in emails:
            email = email.strip().lower()

            if re.fullmatch(
                r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
                email
            ):
                if "csr" in email or "sustainability" in email:
                    category = "Possible CSR email - verify"
                elif any(x in email for x in [
                    "career", "hr", "job", "alumni",
                    "marketing", "sales", "investor",
                    "compliance", "support"
                ]):
                    category = "General/Other - not CSR verified"
                else:
                    category = "General email - not CSR verified"

                records.append({
                    "Company Name": company,
                    "Field Type": "Email",
                    "Extracted Value": email,
                    "Classification": category,
                    "Source URL": url,
                    "Status": "Candidate - needs verification"
                })

        phone_pattern = (
            r'(?<!\d)(?:\+91[\s-]?)?'
            r'[6-9]\d{9}(?!\d)|'
            r'(?<!\d)0\d{2,4}[\s-]?\d{6,8}(?!\d)'
        )

        for phone in set(re.findall(phone_pattern, text)):
            if valid_phone(phone):
                records.append({
                    "Company Name": company,
                    "Field Type": "Phone",
                    "Extracted Value": phone,
                    "Classification": "Phone candidate",
                    "Source URL": url,
                    "Status": "Candidate - needs verification"
                })

    except Exception as error:
        print("Page issue:", str(error)[:150])

    return records, list(set(contact_pages))


def save_rows(rows, filename):
    if not rows:
        return

    df = pd.DataFrame(rows)
    exists = os.path.exists(filename)

    df.to_csv(
        filename,
        mode="a",
        header=not exists,
        index=False,
        encoding="utf-8-sig"
    )


def main():
    companies = pd.read_csv(INPUT_FILE, dtype=str)
    companies = companies["Company Name"].dropna().str.strip()
    companies = companies[companies != ""]

    completed = set()

    if os.path.exists(SUMMARY_FILE):
        old = pd.read_csv(SUMMARY_FILE, dtype=str)
        completed = set(old["Company Name"].dropna())

    total = len(companies)
    print("TOTAL COMPANIES:", total)
    print("ALREADY COMPLETED:", len(completed))
    print("REMAINING:", total - len(completed))

    for number, company in enumerate(companies, start=1):

        if company in completed:
            continue

        print(f"\n[{number}/{total}] Researching: {company}")

        websites = search_company(company)
        records = []

        for website in websites:
            records.append({
                "Company Name": company,
                "Field Type": "Website",
                "Extracted Value": website,
                "Classification": "Potential website",
                "Source URL": website,
                "Status": "Candidate - verify legal identity"
            })

            page_records, contact_pages = extract_page(
                website, company
            )
            records.extend(page_records)

            for contact_url in contact_pages[:1]:
                contact_records, _ = extract_page(
                    contact_url, company
                )
                records.extend(contact_records)

            time.sleep(0.5)

        # Remove duplicate records for this company
        unique_records = {}
        for record in records:
            key = (
                record["Field Type"],
                record["Extracted Value"].lower(),
                record["Source URL"]
            )
            unique_records[key] = record

        records = list(unique_records.values())
        save_rows(records, RECORDS_FILE)

        emails = sum(r["Field Type"] == "Email" for r in records)
        phones = sum(r["Field Type"] == "Phone" for r in records)

        summary_row = [{
            "Company Name": company,
            "Websites Found": len(websites),
            "Emails Found": emails,
            "Phones Found": phones,
            "Status": "Results found" if records else "Not found"
        }]

        save_rows(summary_row, SUMMARY_FILE)

        print(
            "Websites:", len(websites),
            "| Emails:", emails,
            "| Phones:", phones
        )

        time.sleep(1)

    print("\nBULK RESEARCH FINISHED!")
    print("Summary:", SUMMARY_FILE)
    print("Records:", RECORDS_FILE)

    if os.path.exists(SUMMARY_FILE):
        summary = pd.read_csv(SUMMARY_FILE)

        records = (
            pd.read_csv(RECORDS_FILE)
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

        print("FINAL EXCEL:", FINAL_FILE)
        print("Companies completed:", len(summary))


if __name__ == "__main__":
    main()
