
import requests
from bs4 import BeautifulSoup

urls = [
    "https://www.3i-infotech.com/",
    "https://www.3i-infotech.com/contact-us/"
]

headers = {"User-Agent": "Mozilla/5.0"}

for url in urls:
    print("\nURL:", url)

    try:
        response = requests.get(
            url,
            headers=headers,
            timeout=20
        )

        print("Status:", response.status_code)

        soup = BeautifulSoup(response.text, "html.parser")

        title = soup.title.get_text(strip=True) if soup.title else "NA"
        print("Title:", title)

        emails = set()
        phones = set()

        for link in soup.find_all("a", href=True):
            href = link["href"]

            if href.startswith("mailto:"):
                emails.add(href.replace("mailto:", "").split("?")[0])

            elif href.startswith("tel:"):
                phones.add(href.replace("tel:", ""))

        print("Emails:", sorted(emails))
        print("Phone links:", sorted(phones))

    except Exception as error:
        print("Error:", error)
