
import requests
from bs4 import BeautifulSoup

url = "https://www.20microns.com/contact-us/reach-us"

headers = {
    "User-Agent": "Mozilla/5.0"
}

response = requests.get(url, headers=headers, timeout=30)
soup = BeautifulSoup(response.text, "html.parser")

print("WEBSITE STATUS:", response.status_code)

print("\nCONTACT PAGE TEXT:")

for text in soup.stripped_strings:
    print(text)
