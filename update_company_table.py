from pathlib import Path

path = Path("app.py")
code = path.read_text(encoding="utf-8")

start_marker = '            if filtered_companies:\n'
end_marker = '                company = st.session_state.get("gujarat_selected_company", "")\n'

start = code.find(start_marker, code.find('elif page == "Gujarat District Map":'))
end = code.find(end_marker, start)

if start == -1 or end == -1:
    raise SystemExit("ERROR: Company list section nahi mila. app.py unchanged.")

replacement = '''            if filtered_companies:
                st.markdown("#### Select a company from the table")

                company_table_rows = []

                for company_name in filtered_companies:
                    company_items = [
                        x for x in info["records"]
                        if str(x.get("company_name", "")).strip() == company_name
                    ]

                    company_amount = sum(
                        float(x.get("csr_amount_cr") or 0)
                        for x in company_items
                    )

                    company_sectors = sorted({
                        str(sector)
                        for x in company_items
                        for sector in (x.get("csr_sectors") or [])
                        if sector
                    })

                    company_years = sorted({
                        str(year)
                        for x in company_items
                        for year in (
                            x.get("financial_years")
                            or [x.get("financial_year", "")]
                        )
                        if year
                    })

                    company_table_rows.append({
                        "Company Name": company_name,
                        "CSR Amount (Cr)": round(company_amount, 3),
                        "CSR Sector": ", ".join(company_sectors) or "Not available",
                        "Financial Year": ", ".join(company_years) or "Not available"
                    })

                company_df = pd.DataFrame(company_table_rows)

                selection = st.dataframe(
                    company_df,
                    use_container_width=True,
                    hide_index=True,
                    on_select="rerun",
                    selection_mode="single-row",
                    key=f"gujarat_company_table_{selected}"
                )

                selected_rows = selection.selection.rows

                if selected_rows:
                    selected_row = selected_rows[0]
                    selected_company_name = company_df.iloc[selected_row]["Company Name"]

                    st.session_state["gujarat_selected_company"] = selected_company_name

                if len(filtered_companies) > 100:
                    st.info("Search by company name to find companies beyond the first 100 results.")

'''
code = code[:start] + replacement + code[end:]
path.write_text(code, encoding="utf-8")

print("SUCCESS: Company list changed to interactive table.")
print("Columns: Company Name, CSR Amount (Cr), CSR Sector, Financial Year")
print("Company profile section preserved.")
print("Other dashboard pages preserved.")
