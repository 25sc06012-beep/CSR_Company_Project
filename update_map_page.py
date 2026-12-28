from pathlib import Path

path = Path("app.py")
source = path.read_text(encoding="utf-8")

start = "# PAGE 3: GUJARAT DISTRICT MAP / EXPLORER"
end = "# PAGE 4: CSR ANALYTICS"

if source.count(start) != 1 or source.count(end) != 1:
    raise SystemExit("ERROR: Page markers not found exactly once. app.py unchanged.")

replacement = r'''# PAGE 3: GUJARAT INTERACTIVE DISTRICT MAP
# =====================================================

elif page == "Gujarat District Map":

    st.markdown(
        '<div class="main-title">Gujarat CSR Intelligence Map</div>',
        unsafe_allow_html=True
    )

    st.write(
        "Explore district-wise CSR amount, contribution percentage "
        "and companies using the geographical map."
    )

    if not db_connected:
        st.error("MongoDB connection unavailable.")

    else:
        try:
            import json

            geojson_path = "data/gujarat_districts_arcgis.geojson"

            with open(geojson_path, "r", encoding="utf-8") as file:
                gujarat_geojson = json.load(file)

            project_records = list(
                project_collection.find(
                    {},
                    {
                        "_id": 0,
                        "district": 1,
                        "company_name": 1,
                        "csr_amount_cr": 1,
                        "district_csr_amount_cr": 1,
                        "district_csr_contribution_percent": 1,
                        "district_company_count": 1,
                        "activity_record_count": 1,
                        "financial_years": 1,
                        "csr_sectors": 1
                    }
                )
            )

            if not project_records:
                st.warning("No CSR activity records found in MongoDB.")

            else:
                project_df = pd.DataFrame(project_records)

                # GeoJSON and MongoDB district name matching
                name_mapping = {
                    "Ahmadabad": "Ahmedabad",
                    "Dohad": "Dahod",
                    "Dang": "Dangs"
                }

                district_summary = (
                    project_df
                    .drop_duplicates(subset=["district"])
                    .copy()
                )

                map_rows = []

                for feature in gujarat_geojson["features"]:
                    geo_name = feature["properties"].get("name", "")
                    db_name = name_mapping.get(geo_name, geo_name)

                    matching = district_summary[
                        district_summary["district"] == db_name
                    ]

                    if not matching.empty:
                        row = matching.iloc[0]
                        amount = row.get("district_csr_amount_cr")
                        percent = row.get(
                            "district_csr_contribution_percent"
                        )
                        companies = row.get("district_company_count")
                    else:
                        amount = None
                        percent = None
                        companies = None

                    map_rows.append({
                        "geo_name": geo_name,
                        "district": db_name,
                        "csr_amount_cr": amount,
                        "csr_percent": percent,
                        "companies": companies
                    })

                map_df = pd.DataFrame(map_rows)

                total_projects = len(project_df)
                total_companies = project_df["company_name"].nunique()
                districts_with_data = int(
                    map_df["csr_amount_cr"].notna().sum()
                )

                m1, m2, m3, m4 = st.columns(4)

                m1.metric("CSR Activity Records", f"{total_projects:,}")
                m2.metric("Companies", f"{total_companies:,}")
                m3.metric("Districts with Data", districts_with_data)
                m4.metric(
                    "Total CSR Amount",
                    f"₹{project_df.drop_duplicates('district')['district_csr_amount_cr'].fillna(0).sum():,.2f} Cr"
                )

                st.divider()

                st.markdown("### Gujarat District-wise CSR Map")

                fig = px.choropleth(
                    map_df,
                    geojson=gujarat_geojson,
                    locations="geo_name",
                    featureidkey="properties.name",
                    color="csr_percent",
                    color_continuous_scale="YlOrRd",
                    hover_name="district",
                    hover_data={
                        "geo_name": False,
                        "csr_amount_cr": ":.2f",
                        "csr_percent": ":.2f",
                        "companies": True
                    },
                    labels={
                        "csr_amount_cr": "CSR Amount (₹ Cr)",
                        "csr_percent": "CSR Contribution (%)",
                        "companies": "Companies"
                    }
                )

                fig.update_geos(
                    fitbounds="locations",
                    visible=False,
                    bgcolor="rgba(0,0,0,0)"
                )

                fig.update_traces(
                    marker_line_color="white",
                    marker_line_width=1.2
                )

                fig.update_layout(
                    height=650,
                    margin={"r": 5, "t": 15, "l": 5, "b": 5},
                    paper_bgcolor="rgba(0,0,0,0)",
                    coloraxis_colorbar_title="CSR %"
                )

                chart_event = st.plotly_chart(
                    fig,
                    use_container_width=True,
                    key="gujarat_csr_choropleth",
                    on_select="rerun",
                    selection_mode="points"
                )

                # Read a selected map point when Plotly provides one
                clicked_geo_name = None

                try:
                    selected_points = chart_event.selection.points
                    if selected_points:
                        clicked_geo_name = selected_points[0].get("location")
                except Exception:
                    pass

                selected_db_district = None

                if clicked_geo_name:
                    selected_rows = map_df[
                        map_df["geo_name"] == clicked_geo_name
                    ]
                    if not selected_rows.empty:
                        selected_db_district = selected_rows.iloc[0]["district"]

                st.caption(
                    "Map colours represent reported CSR contribution. "
                    "Grey/no-data districts have no matching district record "
                    "in the current source dataset."
                )

                st.markdown("### Explore a District")

                district_options = map_df["district"].tolist()

                default_index = 0
                if selected_db_district in district_options:
                    default_index = district_options.index(
                        selected_db_district
                    )

                selected_district = st.selectbox(
                    "Select district (or select a district on the map)",
                    district_options,
                    index=default_index,
                    key="gujarat_district_selector"
                )

                selected_map_row = map_df[
                    map_df["district"] == selected_district
                ].iloc[0]

                d1, d2, d3 = st.columns(3)

                d1.metric(
                    "CSR Amount",
                    (
                        f"₹{selected_map_row['csr_amount_cr']:,.2f} Cr"
                        if pd.notna(selected_map_row["csr_amount_cr"])
                        else "No Data"
                    )
                )

                d2.metric(
                    "CSR Contribution",
                    (
                        f"{selected_map_row['csr_percent']:.2f}%"
                        if pd.notna(selected_map_row["csr_percent"])
                        else "No Data"
                    )
                )

                d3.metric(
                    "Companies",
                    (
                        f"{int(selected_map_row['companies']):,}"
                        if pd.notna(selected_map_row["companies"])
                        else "No Data"
                    )
                )

                district_records = list(
                    project_collection.find(
                        {"district": selected_district},
                        {"_id": 0}
                    ).sort("company_name", 1)
                )

                district_df = pd.DataFrame(district_records)

                st.divider()
                st.markdown(
                    "### Companies and CSR Activities — "
                    + selected_district
                )

                if district_df.empty:
                    st.info(
                        "No CSR company activity is available for this "
                        "district in the current dataset."
                    )

                else:
                    display_columns = [
                        col for col in [
                            "company_name",
                            "district",
                            "csr_amount_cr",
                            "activity_record_count",
                            "financial_years",
                            "csr_sectors"
                        ]
                        if col in district_df.columns
                    ]

                    st.dataframe(
                        district_df[display_columns],
                        use_container_width=True,
                        hide_index=True
                    )

                    company_names = sorted(
                        district_df["company_name"]
                        .dropna()
                        .unique()
                        .tolist()
                    )

                    st.markdown("### Open Company Profile")

                    if company_names:
                        selected_company = st.selectbox(
                            "Select a CSR Company",
                            company_names,
                            key="map_company_select"
                        )

                        if selected_company:
                            st.markdown("#### " + selected_company)
                            show_company_profile(selected_company)
                            show_activity_details(selected_company)

                            st.markdown("### Data Source")
                            st.write("Source: MCA CSR Master Working")
                            st.warning(
                                "Imported source records are available. "
                                "Independent verification is pending."
                            )

                st.divider()
                st.markdown("### District Boundary Status")
                st.info(
                    "The current boundary file contains 33 districts. "
                    "Vav-Tharad is not separately mapped because its "
                    "boundary geometry is pending verification."
                )

        except PyMongoError as e:
            st.error("Could not load CSR map data from MongoDB.")
            st.caption(str(e))

        except Exception as e:
            st.error("Map page encountered an error.")
            st.exception(e)


'''

updated = (
    source[:source.index(start)]
    + replacement
    + source[source.index(end):]
)

path.write_text(updated, encoding="utf-8")
print("SUCCESS: Only Gujarat District Map page was replaced.")
print("Other dashboard pages were preserved.")
