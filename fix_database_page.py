from pathlib import Path
import re

path = Path("app.py")
code = path.read_text(encoding="utf-8")

# Fix company count: count unique companies in csr_projects
old = '''def get_company_count():
    if not db_connected:
        return 0

    return company_collection.count_documents({})'''

new = '''def get_company_count():
    if not db_connected:
        return 0

    return len(project_collection.distinct("company_name"))'''

if old not in code:
    raise SystemExit("ERROR: Company count function not found. No changes made.")

code = code.replace(old, new, 1)

# Replace Company Database page
start = code.find('elif page == "Company Database":')
end = code.find('# PAGE 6: ABOUT SYSTEM', start)

if start == -1 or end == -1:
    raise SystemExit("ERROR: Company Database section not found. No changes made.")

replacement = '''elif page == "Company Database":

    st.markdown(
        '<div class="main-title">Company Database</div>',
        unsafe_allow_html=True
    )

    if not db_connected:
        st.error("MongoDB is not connected.")
    else:
        try:
            pipeline = [
                {"$match": {"company_name": {"$exists": True, "$ne": ""}}},
                {"$group": {
                    "_id": "$company_name",
                    "districts": {"$addToSet": "$district"},
                    "financial_years": {"$addToSet": "$financial_year"},
                    "activity_records": {"$sum": 1}
                }},
                {"$sort": {"_id": 1}}
            ]

            records = list(project_collection.aggregate(pipeline))
            total = len(records)

            st.metric("Total Unique Companies", format_number(total))
            st.metric("Total CSR Activity Records", format_number(get_project_count()))

            if records:
                df = pd.DataFrame(records).rename(columns={
                    "_id": "Company Name",
                    "districts": "Districts",
                    "financial_years": "Financial Years",
                    "activity_records": "CSR Activity Records"
                })

                st.markdown("### Company Records")
                search = st.text_input("Search Company")
                if search.strip():
                    df = df[df["Company Name"].str.contains(
                        search.strip(), case=False, na=False
                    )]

                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True
                )
                st.caption(f"Showing {len(df):,} companies.")
            else:
                st.warning("No company records found in csr_projects.")

        except PyMongoError as e:
            st.error(f"Unable to load company database: {e}")


'''

code = code[:start] + replacement + code[end:]

backup = Path("app_before_database_fix.py")
backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(code, encoding="utf-8")

print("SUCCESS: Database count and Company Database page updated.")
print("Backup:", backup)
