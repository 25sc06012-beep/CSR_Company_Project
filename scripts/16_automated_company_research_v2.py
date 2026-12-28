
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urljoin, urlparse
import re
import time

INPUT_FILE = "output/CSR_Pilot_5_Companies.xlsx"
OUTPUT_FILE = "output/CSR_Automated_Pilot_Results_V2.xlsx"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

def search_company(company):

    queries = [
        f'"{company}" official website',
        f'"{company}" contact email phone'
    ]

    results = []

    try:
        with DDGS() as ddgs:
            for query in queries:
                items = ddgs.text(query, max_results=5)

                for item in items:
                    url = item.get("href", "")

                    if not url.startswith("http"):
                        continue

                    domain = urlparse(url).netloc.lower()

                    results.append({
                        "title": item.get("title", ""),
                        "description": item.get("body", ""),
                        "url": url,
                        "domain": domain
                    })

                time.sleep(2)

    except Exception as e:
        print("Search error:", e)

    # Remove duplicate URLs
    unique = {}

    for item in results:
        unique[item["url"]] = item

    return list(unique.values())


def extract_page(url):

    records = []

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=15
        )

        if response.status_code != 200:
            return records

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

            if href.startswith("mailto:"):
                emails.add(
                    href.replace("mailto:", "").split("?")[0]
                )

        phones = set(
            re.findall(
                r'(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)|'
                r'(?<!\d)0\d{2,4}[\s-]?\d{6,8}(?!\d)',
                page_text
            )
        )

        for email in emails:
            records.append({
                "Field Type": "Email",
                "Extracted Value": email,
                "Source URL": url
            })

        for phone in phones:
            records.append({
                "Field Type": "Phone",
                "Extracted Value": phone,
                "Source URL": url
            })

        # Find contact page links
        for link in soup.find_all("a", href=True):

            link_text = link.get_text(" ", strip=True).lower()
            href = link["href"].lower()

            if "contact" in link_text or "contact" in href:

                contact_url = urljoin(url, link["href"])

                if urlparse(contact_url).netloc == urlparse(url).netloc:
                    records.append({
                        "Field Type": "Contact Page",
                        "Extracted Value": contact_url,
                        "Source URL": url
                    })

    except Exception as e:
        print("Page error:", url, e)

    return records


def main():

    companies = pd.read_excel(INPUT_FILE)

    all_records = []

    for company in companies["Company Name"].dropna():

        print("\nResearching:", company)

        search_results = search_company(company)

        for result in search_results:

            url = result["url"]
            domain = result["domain"]

            # Skip obvious unrelated and directory domains
            if any(x in domain for x in [
                "wikipedia.org",
                "linkedin.com",
                "companydetails.in",
                "zaubacorp.com",
                "easyleadz.com",
                "thecompanycheck.com",
                "infobel.com",
                "volza.com"
            ]):
                source_type = "Third-party source"
            else:
                source_type = "Potential company website"

            all_records.append({
                "Company Name": company,
                "Field Type": "Website",
                "Extracted Value": url,
                "Source URL": url,
                "Source Type": source_type,
                "Verification Status": "Needs verification"
            })

            page_records = extract_page(url)

            for record in page_records:

                all_records.append({
                    "Company Name": company,
                    "Field Type": record["Field Type"],
                    "Extracted Value": record["Extracted Value"],
                    "Source URL": record["Source URL"],
                    "Source Type": source_type,
                    "Verification Status": "Needs verification"
                })

            time.sleep(1)

        print("Completed:", company)

    result_df = pd.DataFrame(all_records)

    result_df.drop_duplicates(
        subset=[
            "Company Name",
            "Field Type",
            "Extracted Value",
            "Source URL"
        ],
        inplace=True
    )

    result_df.to_excel(OUTPUT_FILE, index=False)

    print("\n================================")
    print("VERSION 2 RESEARCH COMPLETED!")
    print("Total Research Records:", len(result_df))
    print("Output File:", OUTPUT_FILE)
    print("================================")


if __name__ == "__main__":
    main()
