
import pandas as pd
import requests
import re
import time

from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urljoin, urlparse

INPUT_FILE = "output/CSR_Pilot_5_Companies.xlsx"
OUTPUT_FILE = "output/CSR_Batch_Research_Results.xlsx"

HEADERS = {"User-Agent": "Mozilla/5.0"}
TIMEOUT = 15

# Known directories and unrelated platforms
BLOCKED_DOMAINS = [
    "wikipedia.org",
    "linkedin.com",
    "facebook.com",
    "instagram.com",
    "youtube.com",
    "companydetails.in",
    "zaubacorp.com",
    "easyleadz.com",
    "thecompanycheck.com",
    "justdial.com",
    "indiamart.com",
    "tofler.in",
    "volza.com",
    "infobel.com"
]

# Emails that should not be treated as CSR contacts
NON_CSR_EMAIL_WORDS = [
    "career", "hr", "job", "alumni",
    "marketing", "sales", "investor",
    "compliance", "support", "customer"
]

def is_blocked(url):
    domain = urlparse(url).netloc.lower()
    return any(x in domain for x in BLOCKED_DOMAINS)


def search_company(company):
    results = []

    queries = [
        f'"{company}" official website',
        f'"{company}" contact us'
    ]

    try:
        with DDGS() as ddgs:
            for query in queries:
                items = ddgs.text(query, max_results=6)

                for item in items:
                    url = item.get("href", "")

                    if not url.startswith("http"):
                        continue

                    if is_blocked(url):
                        continue

                    results.append({
                        "URL": url,
                        "Title": item.get("title", ""),
                        "Description": item.get("body", "")
                    })

                time.sleep(2)

    except Exception as error:
        print("Search error:", error)

    unique = {}

    for item in results:
        domain = urlparse(item["URL"]).netloc.lower()
        unique[domain] = item

    return list(unique.values())[:5]


def valid_phone(phone):
    digits = re.sub(r"\D", "", phone)

    # Indian mobile number
    if len(digits) == 10 and digits[0] in "6789":
        return True

    if digits.startswith("91") and len(digits) == 12:
        return digits[2] in "6789"

    # Indian landline with STD code
    if digits.startswith("0") and 10 <= len(digits) <= 12:
        return True

    return False


def classify_email(email):
    email = email.lower()

    if any(word in email for word in NON_CSR_EMAIL_WORDS):
        return "General/Other - Not CSR verified"

    if "csr" in email or "sustainability" in email:
        return "Possible CSR email - Verify"

    return "General email - CSR not verified"


def extract_page(url, company):
    records = []

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=TIMEOUT
        )

        if response.status_code != 200:
            return records, []

        # Do not process PDF or non-HTML files
        content_type = response.headers.get("Content-Type", "").lower()

        if "text/html" not in content_type:
            return records, []

        soup = BeautifulSoup(response.text, "html.parser")
        page_text = soup.get_text(" ", strip=True)

        emails = set(
            re.findall(
                r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
                page_text
            )
        )

        for link in soup.find_all("a", href=True):
            href = link["href"]

            if href.lower().startswith("mailto:"):
                email = href[7:].split("?")[0].strip()
                emails.add(email)

        for email in emails:
            if not re.fullmatch(
                r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
                email
            ):
                continue

            records.append({
                "Company Name": company,
                "Field Type": "Email",
                "Extracted Value": email,
                "Email Classification": classify_email(email),
                "Source URL": url,
                "Verification Status": "Needs manual verification"
            })

        phone_pattern = (
            r'(?<!\d)(?:\+91[\s-]?)?'
            r'[6-9]\d{9}(?!\d)|'
            r'(?<!\d)0\d{2,4}[\s-]?\d{6,8}(?!\d)'
        )

        phones = set(re.findall(phone_pattern, page_text))

        for phone in phones:
            if valid_phone(phone):
                records.append({
                    "Company Name": company,
                    "Field Type": "Phone",
                    "Extracted Value": phone,
                    "Email Classification": "",
                    "Source URL": url,
                    "Verification Status": "Needs manual verification"
                })

        contact_pages = []

        for link in soup.find_all("a", href=True):
            href = link["href"]
            text = link.get_text(" ", strip=True).lower()

            if "contact" in text or "contact" in href.lower():
                contact_url = urljoin(url, href)

                if (
                    urlparse(contact_url).netloc
                    == urlparse(url).netloc
                ):
                    contact_pages.append(contact_url)

        return records, list(set(contact_pages))

    except Exception as error:
        print("Page error:", url, error)
        return records, []


def main():
    companies = pd.read_excel(INPUT_FILE, dtype=str)

    all_records = []
    summary = []

    for company in companies["Company Name"].dropna():

        print("\nResearching:", company)

        company_records = []
        websites = search_company(company)

        for result in websites:
            website = result["URL"]

            company_records.append({
                "Company Name": company,
                "Field Type": "Website",
                "Extracted Value": website,
                "Email Classification": "",
                "Source URL": website,
                "Verification Status": "Potential website - verify legal identity"
            })

            page_records, contact_pages = extract_page(
                website, company
            )

            company_records.extend(page_records)

            # Visit up to two contact pages on the same domain
            for contact_url in contact_pages[:2]:
                contact_records, _ = extract_page(
                    contact_url, company
                )

                company_records.extend(contact_records)

            time.sleep(1)

        # Remove duplicate records
        seen = set()
        for record in company_records:
            key = (
                record["Company Name"],
                record["Field Type"],
                record["Extracted Value"],
                record["Source URL"]
            )

            if key not in seen:
                seen.add(key)
                all_records.append(record)

        summary.append({
            "Company Name": company,
            "Websites Found": len(websites),
            "Emails Found": sum(
                r["Field Type"] == "Email"
                for r in company_records
            ),
            "Phones Found": sum(
                r["Field Type"] == "Phone"
                for r in company_records
            ),
            "Research Status": (
                "Results found" if company_records
                else "No results - manual research needed"
            )
        })

    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        pd.DataFrame(summary).to_excel(
            writer, sheet_name="Company Summary", index=False
        )

        pd.DataFrame(all_records).to_excel(
            writer, sheet_name="Research Records", index=False
        )

    print("\nBATCH RESEARCH COMPLETED!")
    print("Companies processed:", len(summary))
    print("Total research records:", len(all_records))
    print("Output:", OUTPUT_FILE)


if __name__ == "__main__":
    main()
