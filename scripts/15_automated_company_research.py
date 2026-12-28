
import pandas as pd
import requests
from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urljoin, urlparse
import re
import time

INPUT_FILE = "output/CSR_Pilot_5_Companies.xlsx"
OUTPUT_FILE = "output/CSR_Automated_Pilot_Results.xlsx"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

def search_company(company):

    print("\nSearching:", company)

    queries = [
        f'"{company}" official website India',
        f'"{company}" contact email phone'
    ]

    results = []

    try:
        with DDGS() as ddgs:

            for query in queries:

                search_results = ddgs.text(
                    query,
                    max_results=5
                )

                for item in search_results:

                    url = item.get("href", "")

                    if url.startswith("http"):
                        results.append({
                            "title": item.get("title", ""),
                            "description": item.get("body", ""),
                            "url": url
                        })

                time.sleep(2)

    except Exception as e:
        print("Search error:", e)

    return results


def extract_website_details(url):

    details = {
        "Website": url,
        "Contact Page": "",
        "Emails": set(),
        "Phones": set(),
        "Address Text": "",
        "Source URLs": set()
    }

    try:

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=20
        )

        if response.status_code != 200:
            return details

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        details["Source URLs"].add(url)

        page_text = soup.get_text(" ", strip=True)

        emails = re.findall(
            r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',
            page_text
        )

        for email in emails:
            details["Emails"].add(email.lower())

        for link in soup.find_all("a", href=True):

            href = link["href"]

            if href.startswith("mailto:"):
                details["Emails"].add(
                    href.replace("mailto:", "").split("?")[0].lower()
                )

            if href.startswith("tel:"):
                details["Phones"].add(
                    href.replace("tel:", "")
                )

            link_text = link.get_text(" ", strip=True).lower()

            if "contact" in link_text or "contact" in href.lower():

                contact_url = urljoin(url, href)

                if urlparse(contact_url).netloc == urlparse(url).netloc:
                    details["Contact Page"] = contact_url

        return details

    except Exception as e:

        print("Website error:", e)

        return details


def main():

    companies = pd.read_excel(INPUT_FILE)

    all_data = []

    for company in companies["Company Name"].dropna():

        search_results = search_company(company)

        company_emails = set()
        company_phones = set()
        company_websites = set()
        source_urls = set()
        contact_pages = set()

        for result in search_results:

            url = result["url"]

            company_websites.add(url)

            website_data = extract_website_details(url)

            company_emails.update(website_data["Emails"])
            company_phones.update(website_data["Phones"])
            source_urls.update(website_data["Source URLs"])

            if website_data["Contact Page"]:
                contact_pages.add(website_data["Contact Page"])

            time.sleep(1)

        all_data.append({

            "Company Name": company,

            "Possible Websites": " | ".join(
                sorted(company_websites)
            ),

            "Contact Pages": " | ".join(
                sorted(contact_pages)
            ),

            "Emails Found": " | ".join(
                sorted(company_emails)
            ),

            "Phone Numbers Found": " | ".join(
                sorted(company_phones)
            ),

            "Source URLs": " | ".join(
                sorted(source_urls)
            ),

            "Verification Status": "Manual verification required"

        })

        print("Completed:", company)

    result_df = pd.DataFrame(all_data)

    result_df.to_excel(
        OUTPUT_FILE,
        index=False
    )

    print("\n================================")
    print("AUTOMATED PILOT RESEARCH DONE!")
    print("Companies Processed:", len(result_df))
    print("Output:", OUTPUT_FILE)
    print("================================")


if __name__ == "__main__":
    main()
