from pathlib import Path

p = Path("app.py")
source = p.read_text(encoding="utf-8")

start_marker = 'elif page == "Gujarat District Map":'
end_marker = '# PAGE 4: CSR ANALYTICS'

start = source.find(start_marker)
end = source.find(end_marker, start)

if start == -1 or end == -1:
    raise SystemExit("ERROR: Map section markers not found. app.py was not changed.")

new_map = '''elif page == "Gujarat District Map":
    import json
    import plotly.graph_objects as go
    from streamlit_plotly_events import plotly_events

    st.markdown("## Gujarat CSR Contribution Map")
    st.caption("Explore district-wise CSR contribution. Select any district on the map to view its companies and activities.")

    geo_path = Path("data/gujarat_districts_arcgis.geojson")

    if not geo_path.exists():
        st.error("Gujarat district GeoJSON file not found.")
    elif not db_connected:
        st.error("MongoDB is not connected.")
    else:
        with open(geo_path, encoding="utf-8") as f:
            geojson = json.load(f)

        geo_to_db = {
            "Ahmadabad": "Ahmedabad",
            "Dohad": "Dahod",
            "Dang": "Dangs"
        }

        records = list(project_collection.find({"state": "Gujarat"}))

        district_records = {}
        for record in records:
            district = str(record.get("district", "")).strip()
            if not district:
                continue
            district_records.setdefault(district, []).append(record)

        summary = {}
        for district, items in district_records.items():
            companies = sorted({
                str(x.get("company_name", "")).strip()
                for x in items if x.get("company_name")
            })

            first = items[0]
            amount = first.get("district_csr_amount_cr")
            percent = first.get("district_csr_contribution_percent")

            if amount is None:
                amount = sum(float(x.get("csr_amount_cr") or 0) for x in items)

            summary[district] = {
                "amount": float(amount or 0),
                "percent": float(percent or 0),
                "companies": companies,
                "records": items
            }

        features = geojson.get("features", [])
        geo_names = []
        z_values = []
        labels = []
        latitudes = []
        longitudes = []
        customdata = []
        no_data = []

        def collect_coords(obj, output):
            if isinstance(obj, list):
                if len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
                    output.append((obj[1], obj[0]))
                else:
                    for child in obj:
                        collect_coords(child, output)

        for feature in features:
            geo_name = str(feature.get("properties", {}).get("name", "")).strip()
            db_name = geo_to_db.get(geo_name, geo_name)
            info = summary.get(db_name)

            geo_names.append(geo_name)
            customdata.append(db_name)

            if info:
                z_values.append(info["percent"])
                labels.append(f"{geo_name}<br>{info['percent']:.2f}%")
            else:
                z_values.append(-1)
                labels.append(f"{geo_name}<br>No data")
                no_data.append(geo_name)

            coords = []
            collect_coords(feature.get("geometry", {}).get("coordinates", []), coords)

            if coords:
                latitudes.append(sum(x[0] for x in coords) / len(coords))
                longitudes.append(sum(x[1] for x in coords) / len(coords))
            else:
                latitudes.append(22.5)
                longitudes.append(71.5)

        max_percent = max([x for x in z_values if x >= 0] or [1])
        max_percent = max(max_percent, 1)

        fig = go.Figure()

        fig.add_trace(go.Choropleth(
            geojson=geojson,
            featureidkey="properties.name",
            locations=geo_names,
            z=z_values,
            zmin=-1,
            zmax=max_percent,
            colorscale=[
                [0.0, "#d9dee7"],
                [0.0001, "#d9dee7"],
                [0.0002, "#fff1cf"],
                [0.25, "#ffd08a"],
                [0.50, "#ff9f43"],
                [0.75, "#f05a28"],
                [1.0, "#a92323"]
            ],
            marker_line_color="#ffffff",
            marker_line_width=1.4,
            colorbar=dict(
                title="CSR Share",
                ticksuffix="%",
                thickness=16,
                len=0.72,
                bgcolor="rgba(255,255,255,0.85)"
            ),
            customdata=customdata,
            hovertemplate="<b>%{location}</b><br>CSR Contribution: %{z:.2f}%<extra></extra>"
        ))

        selected = st.session_state.get("gujarat_selected_district", "Ahmedabad")
        selected_geo = next(
            (g for g, d in zip(geo_names, customdata) if d == selected),
            None
        )

        if selected_geo:
            fig.add_trace(go.Choropleth(
                geojson=geojson,
                featureidkey="properties.name",
                locations=[selected_geo],
                z=[1],
                colorscale=[[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
                showscale=False,
                marker_line_color="#172554",
                marker_line_width=3,
                hoverinfo="skip"
            ))

        fig.add_trace(go.Scattergeo(
            lat=latitudes,
            lon=longitudes,
            text=labels,
            customdata=customdata,
            mode="text",
            textfont=dict(size=10, color="#172033", family="Arial"),
            hovertemplate="<b>%{customdata}</b><extra></extra>",
            showlegend=False
        ))

        fig.update_geos(
            fitbounds="locations",
            visible=False,
            showcountries=False,
            showland=True,
            landcolor="#f8fafc",
            bgcolor="#f8fafc",
            projection_type="mercator"
        )

        fig.update_layout(
            height=680,
            margin=dict(l=5, r=5, t=15, b=5),
            paper_bgcolor="#f8fafc",
            plot_bgcolor="#f8fafc",
            font=dict(family="Arial", color="#172033"),
            clickmode="event+select"
        )

        st.markdown("""
        <style>
        div[data-testid="stPlotlyChart"] {
            border: 1px solid #dbe3ee;
            border-radius: 14px;
            padding: 8px;
            background: #f8fafc;
        }
        </style>
        """, unsafe_allow_html=True)

        events = plotly_events(
            fig,
            click_event=True,
            hover_event=False,
            select_event=False,
            override_height=690,
            key="gujarat_interactive_csr_map"
        )

        if events:
            event = events[0]
            clicked = event.get("customdata") or event.get("location")

            if isinstance(clicked, (list, tuple)):
                clicked = clicked[0] if clicked else None

            if clicked and clicked in summary and clicked != selected:
                st.session_state["gujarat_selected_district"] = clicked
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

            if info["companies"]:
                company = st.selectbox(
                    "Select a CSR Company",
                    info["companies"],
                    key="gujarat_company_select"
                )

                if company:
                    st.markdown(f"#### {company}")

                    company_records = [
                        x for x in info["records"]
                        if str(x.get("company_name", "")).strip() == company
                    ]

                    c1, c2 = st.columns(2)
                    c1.metric("Activity Records", len(company_records))

                    years = sorted({
                        str(y)
                        for x in company_records
                        for y in (x.get("financial_years") or [x.get("financial_year", "")])
                        if y
                    })
                    c2.metric("Financial Years", len(years))

                    sectors = sorted({
                        str(s)
                        for x in company_records
                        for s in (x.get("csr_sectors") or [])
                        if s
                    })

                    st.write("**Financial Years:**", ", ".join(years) if years else "Not available")
                    st.write("**CSR Sectors:**", ", ".join(sectors) if sectors else "Not available")

                    with st.expander("View all activity records"):
                        for index, item in enumerate(company_records, 1):
                            st.markdown(f"**Activity {index}**")
                            st.write("Amount (Cr):", item.get("csr_amount_cr", "Not available"))
                            st.write("Sector:", ", ".join(item.get("csr_sectors") or []) or "Not available")
                            st.write("Financial Year:", item.get("financial_year", "Not available"))
                            st.divider()
            else:
                st.info("No company records are available for this district.")
        else:
            st.info(f"No matching CSR activity records are currently available for {selected}.")
            st.metric("Unique Companies", 0)
            st.metric("CSR Contribution", "No data")

        st.caption("Source: MCA CSR Master Working. Independent verification is pending.")
        st.caption("Map boundary source: Gujarat district GeoJSON. Vav-Tharad is not separately mapped because its boundary geometry is pending verification.")


'''

updated = source[:start] + new_map + source[end:]
p.write_text(updated, encoding="utf-8")
print("SUCCESS: Gujarat District Map section updated.")
print("Other dashboard pages and MongoDB records were not changed.")
