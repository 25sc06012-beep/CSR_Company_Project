from pathlib import Path

p = Path("app.py")
s = p.read_text(encoding="utf-8")

start = s.find("        if events:\n", s.find('events = plotly_events('))
end = s.find('        st.caption("Source: MCA CSR Master Working.', start)

if start == -1 or end == -1:
    raise SystemExit("ERROR: Map interaction section not found. No changes made.")

new_section = '''        if events:
            event = events[0]
            clicked = None

            curve = event.get("curveNumber")
            point = event.get("pointNumber")

            # Trace 0 is the district choropleth.
            # Trace 2 contains district labels.
            if curve == 0 and point is not None:
                idx = int(point)
                if 0 <= idx < len(geo_names):
                    clicked = customdata[idx]

            elif curve == 2 and point is not None:
                idx = int(point)
                if 0 <= idx < len(customdata):
                    clicked = customdata[idx]

            # Fallback for versions returning customdata/location.
            if clicked is None:
                clicked = (
                    event.get("customdata")
                    or event.get("location")
                    or event.get("text")
                )

            if isinstance(clicked, (list, tuple)):
                clicked = clicked[0] if clicked else None

            if clicked is not None:
                clicked = str(clicked).strip()
                clicked = clicked.split("<br>")[0].strip()
                clicked = geo_to_db.get(clicked, clicked)

                if clicked in summary and clicked != selected:
                    st.session_state["gujarat_selected_district"] = clicked
                    st.session_state["gujarat_selected_company"] = ""
                    st.rerun()

        selected = st.session_state.get("gujarat_selected_district", "Ahmedabad")
        info = summary.get(selected)

        st.markdown("---")
        st.markdown("### Selected District Details")

        if info:
            m1, m2, m3 = st.columns(3)
            m1.metric("CSR Amount", f"₹{info['amount']:,.2f} Cr")
            m2.metric("CSR Contribution", f"{info['percent']:.2f}%")
            m3.metric("Unique Companies", f"{len(info['companies']):,}")

            st.markdown(f"### Companies and CSR Activities — {selected}")
            st.caption(f"Companies in selected district: {len(info['companies']):,}")

            search_company = st.text_input(
                "Search company by name",
                key="gujarat_company_search"
            )

            filtered_companies = [
                name for name in info["companies"]
                if search_company.strip().lower() in name.lower()
            ]

            st.caption(f"Showing {min(len(filtered_companies), 100)} of {len(filtered_companies)} matching companies.")

            if filtered_companies:
                st.markdown("#### Click a company to open its details")

                for i in range(0, min(len(filtered_companies), 100), 2):
                    cols = st.columns(2)

                    for j, col in enumerate(cols):
                        index = i + j
                        if index >= min(len(filtered_companies), 100):
                            break

                        company_name = filtered_companies[index]

                        with col:
                            if st.button(
                                company_name,
                                key=f"guj_company_{selected}_{index}_{company_name}",
                                use_container_width=True
                            ):
                                st.session_state["gujarat_selected_company"] = company_name
                                st.rerun()

                if len(filtered_companies) > 100:
                    st.info("Search by company name to find companies beyond the first 100 results.")

                company = st.session_state.get("gujarat_selected_company", "")

                if company in info["companies"]:
                    company_records = [
                        x for x in info["records"]
                        if str(x.get("company_name", "")).strip() == company
                    ]

                    st.markdown("---")
                    st.markdown(f"## {company}")
                    st.markdown("### Company Profile")

                    st.info(
                        "Separate company profile is not yet imported. "
                        "The following information is based on available CSR activity records."
                    )

                    # These details are not present in the current project records.
                    profile_left, profile_right = st.columns(2)
                    profile_left.write("**Contact Person:** Not available")
                    profile_left.write("**Mobile Number:** Not available")
                    profile_left.write("**Email ID:** Not available")
                    profile_right.write("**Company Website:** Not available")
                    profile_right.write("**Head Office Location:** Not available")
                    profile_right.write("**Head Office Address:** Not available")

                    st.markdown("### CSR Activity Summary")

                    total_activity_amount = sum(
                        float(x.get("csr_amount_cr") or 0)
                        for x in company_records
                    )

                    years = sorted({
                        str(y)
                        for x in company_records
                        for y in (
                            x.get("financial_years")
                            or [x.get("financial_year", "")]
                        )
                        if y
                    })

                    sectors = sorted({
                        str(sector)
                        for x in company_records
                        for sector in (x.get("csr_sectors") or [])
                        if sector
                    })

                    a, b, c = st.columns(3)
                    a.metric("Activity Records", len(company_records))
                    b.metric("Activity Amount", f"₹{total_activity_amount:,.3f} Cr")
                    c.metric("Financial Years", len(years))

                    st.write("**Financial Years:**", ", ".join(years) if years else "Not available")
                    st.write("**CSR Sectors:**", ", ".join(sectors) if sectors else "Not available")
                    st.write("**District:**", selected)
                    st.write("**Data Source:**", ", ".join(sorted({
                        str(x.get("source", "Not available"))
                        for x in company_records
                    })))

                    st.markdown("### All CSR Activity Records")

                    for index, item in enumerate(company_records, 1):
                        with st.expander(f"Activity {index} — {item.get('financial_year', 'Year not available')}"):
                            st.write("**Amount (Cr):**", item.get("csr_amount_cr", "Not available"))
                            st.write("**CSR Sectors:**", ", ".join(item.get("csr_sectors") or []) or "Not available")
                            st.write("**Financial Years:**", ", ".join(item.get("financial_years") or []) or item.get("financial_year", "Not available"))
                            st.write("**Source:**", item.get("source", "Not available"))
                            st.write("**Verification:**", item.get("verification_status", "Not available"))

            else:
                st.info("No companies match your search.")

        else:
            st.info(f"No matching CSR activity records are currently available for {selected}.")
            st.metric("Unique Companies", 0)
            st.metric("CSR Contribution", "No data")

'''

s = s[:start] + new_section + s[end:]
p.write_text(s, encoding="utf-8")

print("SUCCESS: District click handling and clickable company profiles updated.")
print("Other dashboard pages and MongoDB records were not changed.")
