
import pandas as pd
from ddgs import DDGS
import time

# Load first 5 pilot companies
input_file = "output/CSR_Pilot_5_Companies.xlsx"
companies = pd.read_excel(input_file)

all_results = []

# Search each company
with DDGS() as ddgs:

    for company in companies["Company Name"]:

        print("\nSearching:", company)

        query = (
            f'"{company}" official website contact email phone CSR'
        )

        try:
            results = ddgs.text(
                query,
                max_results=5
            )

            for result in results:
                all_results.append({
                    "Company Name": company,
                    "Search Title": result.get("title", ""),
                    "Search Description": result.get("body", ""),
                    "Source URL": result.get("href", "")
                })

            print("Search completed:", company)

        except Exception as e:
            print("Search error:", company, e)

        time.sleep(2)

# Convert results into DataFrame
results_df = pd.DataFrame(all_results)

# Save search results
output_file = "output/CSR_Pilot_Search_Results.xlsx"

results_df.to_excel(output_file, index=False)

print("\n--------------------------------")
print("PILOT WEB SEARCH COMPLETED!")
print("Total Search Results:", len(results_df))
print("Output File:", output_file)
print("--------------------------------")
