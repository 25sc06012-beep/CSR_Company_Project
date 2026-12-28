
import os
import re
import time
import pandas as pd
import requests

from bs4 import BeautifulSoup
from ddgs import DDGS
from urllib.parse import urlparse

INPUT_FILE = "output/CSR_Companies_No_Details.csv"
OLD_RECORDS = "output/CSR_100_Pilot_Research_Records.csv"

OUTPUT_FILE = "output/CSR_100_Leadership_Contacts.csv"
SUMMARY_FILE = "output/CSR_100_Leadership_Summary.csv"

TOTAL_COMPANIES = 100
TIMEOUT = 18

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
}

BLOCKED = [
    "linkedin.com", "facebook.com", "instagram.com",
    "wikipedia.org", "justdial.com", "zaubacorp.com",
    "thecompanycheck.com", "easyleadz.com",
    "companydetails.in", "tofler.in"
]

IGNORE_NAMES = {
    "leadership team", "board of directors", "our leaders",
    "management team", "about us", "contact us",
    "our team", "company overview", "executive team",
    "our management", "directors", "leadership"
}

def clean(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def blocked(url):
    domain = urlparse(url).netloc.lower()
    return any(x in domain for x in BLOCKED)


def search_pages(company):
    results = []

    queries = [
        f'"{company}" "Board of Directors" OR "Leadership Team"',
        f'"{company}" management directors official website'
    ]

    for query in queries:
        try:
            with DDGS() as ddgs:
                for item in ddgs.text(query, max_results=5):
                    url = item.get("href", "")

                    if (
                        url.startswith("http")
                        and not blocked(url)
                    ):
                        results.append(url)

        except Exception as error:
            print("Search error:", str(error)[:120])

        time.sleep(0.8)

    return list(dict.fromkeys(results))[:6]


def valid_person_name(name):
    name = clean(name)

    if not name or len(name) < 4 or len(name) > 75:
        return False

    if name.lower() in IGNORE_NAMES:
        return False

    if re.search(r"\d|@|https?://", name):
        return False

    # Names should contain letters and normally multiple words.
    words = name.split()

    if len(words) < 2 or len(words) > 6:
        return False

    if not re.fullmatch(
        r"[A-Za-zÀ-ÿ.' -]+",
        name
    ):
        return False

    return True


def extract_from_card(card):
    found = []

    # First look for the known leadership-card structure.
    name_tags = card.find_all(["h2", "h3", "h4", "h5"])

    for tag in name_tags:
        name = clean(tag.get_text(" ", strip=True))

        if not valid_person_name(name):
            continue

        role = ""

        # Specific pattern used by 20 Microns.
        role_tag = card.select_one(
            ".cp-team-role, .team-role, .leader-role, .designation"
        )

        if role_tag:
            role = clean(role_tag.get_text(" ", strip=True))

        # Generic fallback: nearby span or paragraph.
        if not role:
            for candidate in tag.find_all_next(
                ["span", "p", "small"], limit=4
            ):
                possible_role = clean(
                    candidate.get_text(" ", strip=True)
                )

                if (
                    possible_role
                    and possible_role.lower() != name.lower()
                    and len(possible_role) <= 120
                    and re.search(
                        r"director|chairman|chief|manager|officer|president|"
                        r"secretary|founder|head|executive|ceo|cfo|cto|"
                        r"vice president|md\b",
                        possible_role,
                        re.I
                    )
                ):
                    role = possible_role
                    break

        if role:
            found.append((name, role))

    return found


def extract_people(url, company):
    people = []

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=TIMEOUT
        )

        if response.status_code != 200:
            return people

        if "text/html" not in response.headers.get(
            "Content-Type", ""
        ).lower():
            return people

        soup = BeautifulSoup(response.text, "html.parser")

        # Remove navigation and footer to reduce false matches.
        for tag in soup.find_all([
            "nav", "footer", "header", "script", "style"
        ]):
            tag.decompose()

        title = (
            clean(soup.title.get_text(" ", strip=True))
            if soup.title else ""
        )

        # Specific and common team-card structures.
        cards = soup.select(
            ".cp-team-card, .team-card, .leader-card, "
            ".leadership-card, .director-card, .member-card"
        )

        # Fallback: inspect heading's immediate containers.
        if not cards:
            for heading in soup.find_all(
                ["h2", "h3", "h4", "h5"]
            ):
                parent = heading.parent

                if parent:
                    cards.append(parent)

        for card in cards:
            for name, designation in extract_from_card(card):
                people.append({
                    "Company Name": company,
                    "Contact Person Name": name,
                    "Designation": designation,
                    "Contact Type": "General - Board/Leadership",
                    "Page Title": title,
                    "Source URL": url,
                    "Evidence": clean(
                        card.get_text(" ", strip=True)
                    )[:700],
                    "Verification Status": "Official page candidate - verify current role"
                })

    except Exception as error:
        print("Page error:", str(error)[:120])

    return people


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


def main():
    companies_df = pd.read_csv(INPUT_FILE, dtype=str)

    companies = (
        companies_df["Company Name"]
        .dropna()
        .str.strip()
        .drop_duplicates()
        .head(TOTAL_COMPANIES)
        .tolist()
    )

    completed = set()

    if os.path.exists(SUMMARY_FILE):
        old = pd.read_csv(SUMMARY_FILE, dtype=str)
        completed = set(
            old["Company Name"].dropna().str.strip()
        )

    print("TOTAL COMPANIES:", len(companies))
    print("ALREADY PROCESSED:", len(completed))

    for number, company in enumerate(companies, start=1):

        if company in completed:
            continue

        print(f"\n[{number}/{len(companies)}] {company}")

        urls = search_pages(company)

        # Also use website URLs found in the earlier pilot.
        if os.path.exists(OLD_RECORDS):
            old_records = pd.read_csv(
                OLD_RECORDS,
                dtype=str
            )

            existing = old_records[
                (old_records["Company Name"] == company)
                & (old_records["Field Type"] == "Website")
            ]

            for url in existing["Extracted Value"].dropna():
                if url.startswith("http") and not blocked(url):
                    urls.append(url)

        urls = list(dict.fromkeys(urls))[:8]

        company_people = []

        for url in urls:
            print("  Checking:", url)

            found = extract_people(url, company)
            company_people.extend(found)

            time.sleep(0.5)

        # Remove duplicate names and designations for same company.
        unique = {}

        for person in company_people:
            key = (
                person["Company Name"].lower(),
                person["Contact Person Name"].lower(),
                person["Designation"].lower(),
                person["Source URL"]
            )
            unique[key] = person

        company_people = list(unique.values())

        save_rows(company_people, OUTPUT_FILE)

        save_rows([{
            "Company Name": company,
            "Pages Checked": len(urls),
            "Contact Candidates Found": len(company_people),
            "Status": (
                "Contact candidates found - verify"
                if company_people
                else "No names extracted - manual research needed"
            )
        }], SUMMARY_FILE)

        print("Pages:", len(urls))
        print("Contact candidates:", len(company_people))

        time.sleep(1)

    print("\nLEADERSHIP EXTRACTION FINISHED!")
    print("CONTACTS:", OUTPUT_FILE)
    print("SUMMARY:", SUMMARY_FILE)


if __name__ == "__main__":
    main()
