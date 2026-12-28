import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import json
import re
from pathlib import Path
from streamlit_plotly_events import plotly_events
from db_connection import connect_database
from pymongo.errors import PyMongoError


# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="CSR Intelligence | Gujarat",
    page_icon="C",
    layout="wide",
    initial_sidebar_state="expanded"
)


# =====================================================
# DATABASE CONNECTION
# =====================================================

@st.cache_resource
def get_database():
    return connect_database()


try:
    db = get_database()
    db_connected = True
    db_error = None
except Exception as e:
    db = None
    db_connected = False
    db_error = str(e)


company_collection = db["csr_companies"] if db_connected else None
project_collection = db["csr_projects"] if db_connected else None


# =====================================================
# CUSTOM DESIGN
# =====================================================

st.markdown("""
<style>
.stApp {
    background-color: #F4F7FB;
}
[data-testid="stSidebar"] {
    background-color: #10243A;
}
[data-testid="stSidebar"] * {
    color: white !important;
}
.main-title {
    font-size: 32px;
    font-weight: 750;
    color: #10243A;
}
.sub-title {
    color: #65758B;
    font-size: 14px;
}
div[data-testid="stMetric"] {
    background: white;
    padding: 18px;
    border: 1px solid #E3EAF2;
    border-radius: 12px;
}
div[data-testid="stMetricValue"] {
    color: #10243A;
}
h1, h2, h3 {
    color: #10243A;
}
</style>
""", unsafe_allow_html=True)


# =====================================================
# HELPER FUNCTIONS
# =====================================================

def format_number(value):
    return f"{int(value):,}"


def get_project_count():
    if not db_connected:
        return 0
    return project_collection.count_documents({})


def get_company_count():
    if not db_connected:
        return 0
    return len(project_collection.distinct("company_name"))


def get_district_count():
    if not db_connected:
        return 0
    return len(project_collection.distinct("district"))


def get_unique_activity_companies():
    return get_company_count()


def get_company_profile(company_name):
    if not db_connected:
        return None

    return company_collection.find_one(
        {"Name of CSR Company": company_name},
        {"_id": 0}
    )


def get_company_activity(company_name):
    if not db_connected:
        return []

    return list(
        project_collection.find(
            {"company_name": company_name},
            {"_id": 0}
        ).sort("district", 1)
    )


def show_company_profile(company_name):

    st.markdown("### Company Profile")

    profile = get_company_profile(company_name)

    if profile:
        fields = [
            "Name of CSR Company",
            "CSR contact person name",
            "CSR mobile NO",
            "Email ID",
            "CSR is funded in which sector",
            "SDGs catered",
            "CSR amount spent last year",
            "Company landline No.",
            "Company email ID",
            "Company Website address",
            "HO Location",
            "HO Address",
            "Remarks"
        ]

        profile_data = {
            key: profile.get(key, "Not available")
            for key in fields
        }

        st.dataframe(
            pd.DataFrame(
                list(profile_data.items()),
                columns=["Field", "Details"]
            ),
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info(
            "Detailed company profile is not yet available "
            "in the csr_companies collection."
        )


def show_activity_details(company_name):

    records = get_company_activity(company_name)

    if not records:
        st.info("No CSR activity records found.")
        return

    df = pd.DataFrame(records)

    st.markdown("### CSR Activity Information")

    col1, col2 = st.columns(2)

    col1.metric(
        "Activity Districts",
        df["district"].nunique()
    )

    activity_count = (
        pd.to_numeric(
            df.get("activity_record_count", pd.Series([1] * len(df))),
            errors="coerce"
        ).fillna(0).sum()
    )

    col2.metric("Activity Records", int(activity_count))

    st.write(
        "**Districts:**",
        ", ".join(sorted(df["district"].dropna().unique()))
    )

    years = set()
    sectors = set()

    for values in df.get("financial_years", []):
        if isinstance(values, list):
            years.update(values)

    for values in df.get("csr_sectors", []):
        if isinstance(values, list):
            sectors.update(values)

    st.write(
        "**Financial Years:**",
        ", ".join(sorted(years))
    )

    st.markdown("#### CSR Sectors")

    if sectors:
        for sector in sorted(sectors):
            st.write("- " + sector)
    else:
        st.write("No sector information available.")

    st.markdown("#### District-wise Activity")

    columns = [
        c for c in [
            "district",
            "csr_amount_cr",
            "activity_record_count",
            "financial_years",
            "csr_sectors"
        ] if c in df.columns
    ]

    st.dataframe(
        df[columns],
        use_container_width=True,
        hide_index=True
    )

    st.caption(
        "Source: MCA CSR Master Working. "
        "Independent verification is pending."
    )


def get_district_summary():

    records = list(
        project_collection.find(
            {},
            {"_id": 0}
        )
    )

    if not records:
        return pd.DataFrame()

    df = pd.DataFrame(records)

    summary = (
        df.groupby("district", dropna=True)
        .agg(
            companies=("company_name", "nunique"),
            activity_records=("company_name", "size"),
            csr_amount_cr=("district_csr_amount_cr", "first"),
            csr_percent=("district_csr_contribution_percent", "first")
        )
        .reset_index()
    )

    summary["csr_amount_cr"] = pd.to_numeric(
        summary["csr_amount_cr"], errors="coerce"
    )

    summary["csr_percent"] = pd.to_numeric(
        summary["csr_percent"], errors="coerce"
    )

    return summary


# =====================================================
# SIDEBAR NAVIGATION
# =====================================================

with st.sidebar:

    st.markdown("# CSR INTELLIGENCE")
    st.caption("GUJARAT CSR COMPANY DATABASE")
    st.divider()

    page = st.radio(
        "NAVIGATION",
        [
            "Overview",
            "Company Search",
            "Gujarat District Map",
            "CSR Analytics",
            "Company Database",
            "About System"
        ],
        label_visibility="collapsed"
    )

    st.divider()

    if db_connected:
        st.success("MongoDB Connected")
    else:
        st.error("MongoDB Disconnected")

    st.caption("CSR Intelligence System | 2026")


# =====================================================
# PAGE 1: OVERVIEW
# =====================================================

if page == "Overview":

    st.markdown(
        '<div class="main-title">CSR Intelligence Dashboard</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="sub-title">Gujarat CSR Company Intelligence System</div>',
        unsafe_allow_html=True
    )

    if not db_connected:
        st.error("MongoDB connection unavailable.")
        st.error(db_error)

    else:

        total_projects = get_project_count()
        total_companies = get_company_count()
        total_districts = get_district_count()

        # Calculate total CSR amount from individual activity records.
        amount_records = project_collection.find(
            {"state": "Gujarat"},
            {"csr_amount_cr": 1, "_id": 0}
        )

        total_csr_amount = 0.0

        for record in amount_records:
            try:
                total_csr_amount += float(
                    record.get("csr_amount_cr") or 0
                )
            except (TypeError, ValueError):
                continue

        c1, c2, c3, c4, c5 = st.columns(5)

        c1.metric(
            "CSR Activity Records",
            format_number(total_projects)
        )

        c2.metric(
            "Unique Companies",
            format_number(total_companies)
        )

        c3.metric(
            "Districts with Data",
            format_number(total_districts)
        )

        c4.metric(
            "Company-District Records",
            format_number(total_projects)
        )

        c5.metric(
            "Total CSR Amount",
            f"₹{total_csr_amount:,.2f} Cr"
        )

        st.divider()

        st.markdown("### Gujarat CSR Data Overview")

        if total_projects > 0:

            district_df = get_district_summary()

            col1, col2 = st.columns(2)

            with col1:
                st.markdown("#### Top CSR Districts")

                st.dataframe(
                    district_df.sort_values(
                        "companies", ascending=False
                    ).head(10),
                    use_container_width=True,
                    hide_index=True
                )

            with col2:

                st.markdown("#### District-wise Companies")

                fig = px.bar(
                    district_df.sort_values(
                        "companies", ascending=False
                    ).head(10),
                    x="companies",
                    y="district",
                    orientation="h",
                    title="Top 10 Districts"
                )

                fig.update_layout(
                    yaxis={"categoryorder": "total ascending"},
                    height=400
                )

                st.plotly_chart(fig, use_container_width=True)

        st.info(
            "Company profiles and CSR activity records "
            "are maintained in separate MongoDB collections."
        )


# =====================================================
# PAGE 2: COMPANY SEARCH
# =====================================================

elif page == "Company Search":

    st.markdown(
        '<div class="main-title">Company Search</div>',
        unsafe_allow_html=True
    )

    st.write("Search for a company and explore its CSR information.")

    if not db_connected:
        st.error("MongoDB is not connected.")

    else:

        search_text = st.text_input(
            "Enter CSR Company Name",
            placeholder="Example: 20 MICRONS LIMITED"
        )

        if search_text.strip():

            try:

                search_pattern = re.escape(search_text.strip())

                activity_names = project_collection.distinct(
                    "company_name",
                    {
                        "company_name": {
                            "$regex": search_pattern,
                            "$options": "i"
                        }
                    }
                )

                profile_names = company_collection.distinct(
                    "Name of CSR Company",
                    {
                        "Name of CSR Company": {
                            "$regex": search_pattern,
                            "$options": "i"
                        }
                    }
                )

                company_names = sorted(
                    set(activity_names + profile_names)
                )

                if company_names:

                    selected_company = st.selectbox(
                        "Select Company",
                        company_names,
                        key="company_search_select"
                    )

                    if st.button(
                        "View Company Details",
                        use_container_width=True
                    ):
                        st.session_state["selected_company_search"] = (
                            selected_company
                        )

                    selected = st.session_state.get(
                        "selected_company_search"
                    )

                    if selected:
                        st.divider()
                        st.markdown("## " + selected)
                        show_company_profile(selected)
                        show_activity_details(selected)

                else:
                    st.warning(
                        "Company not found in the current database."
                    )

                    st.info(
                        "Automated company research and admin approval "
                        "workflow can be added as a future feature."
                    )

            except PyMongoError as e:
                st.error("Database search failed.")
                st.caption(str(e))
                # =====================================================
# PAGE 3: GUJARAT INTERACTIVE DISTRICT MAP
# =====================================================

elif page == "Gujarat District Map":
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

        st.caption("Source: MCA CSR Master Working. Independent verification is pending.")
        st.caption("Map boundary source: Gujarat district GeoJSON. Vav-Tharad is not separately mapped because its boundary geometry is pending verification.")
        # =====================================================
# PAGE 4: CSR ANALYTICS
# =====================================================

elif page == "CSR Analytics":

    st.markdown(
        '<div class="main-title">CSR Analytics</div>',
        unsafe_allow_html=True
    )

    st.write(
        "District-wise and sector-wise CSR activity analysis."
    )

    if not db_connected:

        st.error("MongoDB is not connected.")

    else:

        try:

            records = list(
                project_collection.find(
                    {},
                    {"_id": 0}
                )
            )

            if records:

                df = pd.DataFrame(records)

                st.markdown("### District-wise Analysis")

                district_summary = (
                    df.groupby("district")
                    .agg(
                        Companies=("company_name", "nunique"),
                        Activities=("activity_record_count", "sum")
                    )
                    .reset_index()
                    .sort_values("Companies", ascending=False)
                )

                fig = px.bar(
                    district_summary,
                    x="district",
                    y="Companies",
                    title="Companies by District"
                )

                fig.update_layout(
                    xaxis_title="District",
                    yaxis_title="Number of Companies"
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

                st.markdown("### CSR Sector Analysis")

                sector_rows = []

                for _, row in df.iterrows():

                    sectors = row.get("csr_sectors", [])

                    if isinstance(sectors, list):

                        for sector in sectors:

                            sector_rows.append({
                                "Sector": sector,
                                "Company": row["company_name"]
                            })

                if sector_rows:

                    sector_df = pd.DataFrame(sector_rows)

                    sector_summary = (
                        sector_df.groupby("Sector")["Company"]
                        .nunique()
                        .reset_index(name="Companies")
                        .sort_values("Companies", ascending=False)
                    )

                    fig2 = px.bar(
                        sector_summary.head(15),
                        x="Companies",
                        y="Sector",
                        orientation="h",
                        title="Top CSR Sectors"
                    )

                    fig2.update_layout(
                        yaxis={
                            "categoryorder": "total ascending"
                        },
                        height=550
                    )

                    st.plotly_chart(
                        fig2,
                        use_container_width=True
                    )

                st.markdown("### District Data")

                st.dataframe(
                    district_summary,
                    use_container_width=True,
                    hide_index=True
                )

                st.caption(
                    "Sector categories are based on available MCA records. "
                    "This is activity analysis, not verified investment analysis."
                )

            else:

                st.info("No CSR activity data available.")

        except PyMongoError as e:

            st.error("Unable to load CSR analytics.")
            st.caption(str(e))


# =====================================================
# PAGE 5: COMPANY DATABASE
# =====================================================

elif page == "Company Database":

    st.markdown(
        '<div class="main-title">Company Database</div>',
        unsafe_allow_html=True
    )

    if not db_connected:

        st.error("MongoDB is not connected.")

    else:

        try:

            pipeline = [
                {
                    "$match": {
                        "company_name": {
                            "$exists": True,
                            "$ne": ""
                        }
                    }
                },
                {
                    "$group": {
                        "_id": "$company_name",
                        "districts": {
                            "$addToSet": "$district"
                        },
                        "financial_years": {
                            "$addToSet": "$financial_year"
                        },
                        "activity_records": {
                            "$sum": 1
                        }
                    }
                },
                {
                    "$sort": {
                        "_id": 1
                    }
                }
            ]

            records = list(
                project_collection.aggregate(pipeline)
            )

            total = len(records)

            st.metric(
                "Total Unique Companies",
                format_number(total)
            )

            st.metric(
                "Total CSR Activity Records",
                format_number(get_project_count())
            )

            if records:

                df = pd.DataFrame(records).rename(
                    columns={
                        "_id": "Company Name",
                        "districts": "Districts",
                        "financial_years": "Financial Years",
                        "activity_records": "CSR Activity Records"
                    }
                )

                st.markdown("### Company Records")

                search = st.text_input("Search Company")

                if search.strip():

                    df = df[
                        df["Company Name"].str.contains(
                            search.strip(),
                            case=False,
                            na=False
                        )
                    ]

                st.dataframe(
                    df,
                    use_container_width=True,
                    hide_index=True
                )

                st.caption(
                    f"Showing {len(df):,} companies."
                )

                if not df.empty:

                    company_to_open = st.selectbox(
                        "Open Company Details",
                        df["Company Name"].tolist(),
                        key="database_company_select"
                    )

                    if st.button("View Selected Company"):

                        st.session_state[
                            "database_selected_company"
                        ] = company_to_open

                    selected = st.session_state.get(
                        "database_selected_company"
                    )

                    if selected:

                        st.divider()
                        st.markdown("## " + selected)

                        show_company_profile(selected)
                        show_activity_details(selected)

            else:

                st.warning(
                    "No company records found in csr_projects."
                )

        except PyMongoError as e:

            st.error(
                "Unable to load company database."
            )
            st.caption(str(e))


# =====================================================
# PAGE 6: ABOUT SYSTEM
# =====================================================

elif page == "About System":

    st.markdown(
        '<div class="main-title">About CSR Intelligence</div>',
        unsafe_allow_html=True
    )

    st.write("Gujarat CSR Company Intelligence System")

    st.markdown("### System Objectives")

    st.write(
        "This system helps explore CSR companies, "
        "their reported CSR activity locations, "
        "and available company information."
    )

    st.markdown("### Main Features")

    st.write("""
    - Gujarat CSR district map
    - District-wise CSR contribution
    - District-wise company information
    - Company search
    - Company profile display
    - CSR activity information
    - District-wise CSR activity analysis
    - MongoDB-based data storage
    - Source and verification status tracking
    """)

    st.markdown("### Database Structure")

    st.write("**Database:** CSR_Company_Intelligence")

    st.write("**Collection 1:** csr_companies")
    st.write("Stores available company profile information.")

    st.write("**Collection 2:** csr_projects")
    st.write("Stores company-wise CSR activity district information.")

    st.markdown("### Data Information")

    st.write("Source: MCA CSR Master Working")
    st.write("Financial Year: FY 2024-25")

    if db_connected:

        st.write(
            "CSR Activity Records:",
            format_number(get_project_count())
        )

        st.write(
            "Unique Companies:",
            format_number(get_company_count())
        )

        st.write(
            "District Categories:",
            format_number(get_district_count())
        )

    st.warning(
        "Imported activity data is not independently verified. "
        "Company profiles are displayed only when available "
        "in the company database."
    )

    st.divider()

    st.caption("CSR Intelligence System | Gujarat | 2026")
    