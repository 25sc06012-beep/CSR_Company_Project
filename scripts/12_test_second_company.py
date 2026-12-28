
import requests
from bs4 import BeautifulSoup

url = "https://www.20nano.com/contact/"

headers = {
    "User-Agent": "Mozilla/5.0"
}

response = requests.get(url, headers=headers, timeout=30)

print("WEBSITE STATUS:", response.status_code)

soup = BeautifulSoup(response.text, "html.parser")

print("\nPAGE TITLE:")
print(soup.title.get_text(strip=True) if soup.title else "Not found")

print("\nCONTACT PAGE DETAILS:")

for item in soup.stripped_strings:
    print(item)

print("\nEMAIL LINKS:")
for link in soup.find_all("a", href=True):
    if link["href"].startswith("mailto:"):
        print(link["href"].replace("mailto:", ""))

print("\nPHONE LINKS:")
for link in soup.find_all("a", href=True):
    if link["href"].startswith("tel:"):
        print(link["href"].replace("tel:", ""))

print("\nEXTRACTION COMPLETED!")
