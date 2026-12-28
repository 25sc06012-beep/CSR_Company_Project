
from ddgs import DDGS
import time

queries = [
    '"22 Hectare Farmtrade Private Limited" official website',
    '"22 Hectare Farmtrade" contact email phone',
    '"22 Hectare Farmtrade Private Limited" address'
]

with DDGS() as ddgs:

    for query in queries:

        print("\nSEARCH QUERY:", query)
        print("-" * 60)

        try:
            results = ddgs.text(query, max_results=5)

            for result in results:
                print("\nTITLE:", result.get("title", ""))
                print("DESCRIPTION:", result.get("body", ""))
                print("URL:", result.get("href", ""))

        except Exception as e:
            print("Search error:", e)

        time.sleep(2)

print("\nSEARCH COMPLETED!")
