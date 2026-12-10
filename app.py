
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
from io import BytesIO

# ==========================================================
# PAGE CONFIGURATION
# ==========================================================

st.set_page_config(
    page_title="PLM-ERP Intelligence Dashboard",
    page_icon="🏭",
    layout="wide"
)

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "datasets"

RED = "#DC3545"
GREEN = "#198754"
AMBER = "#F0AD4E"
BLUE = "#2471A3"
PURPLE = "#7952B3"

st.markdown("""
<style>
.stApp {
    background-color: #f5f7fb;
}
.block-container {
    padding-top: 1.3rem;
    padding-bottom: 2rem;
}
[data-testid="stMetric"] {
    background: white;
    border: 1px solid #e1e7ef;
    padding: 15px;
    border-radius: 12px;
    box-shadow: 0 2px 7px rgba(0,0,0,0.04);
}
h1, h2, h3 {
    color: #17365D;
}
section[data-testid="stSidebar"] {
    background-color: #edf2f8;
}
</style>
""", unsafe_allow_html=True)


# ==========================================================
# DATASET FILES
# ==========================================================

FILES = {
    "Product Master": "product_master.csv",
    "Component Master": "component_master.csv",
    "ERP Inventory": "erp_inventory.csv",
    "PLM BOM Revision A": "plm_bom_revision_A.csv",
    "PLM BOM Revision B": "plm_bom_revision_B.csv",
    "BOM Revision History": "plm_bom_revision_history.csv",
    "MRP Results": "mrp_results.csv",
    "Engineering Changes": "engineering_changes.csv",
    "Engineering Change Impact": "engineering_change_impact.csv",
    "Purchase Orders": "purchase_orders.csv",
    "Procurement Recommendations": "procurement_recommendations.csv",
    "Production Orders": "production_orders.csv",
    "Supplier Master": "supplier_master.csv",
    "Supplier Performance": "supplier_performance.csv",
    "Dataset Summary": "dataset_summary.csv"
}


@st.cache_data
def load_data(filename):
    path = DATA_DIR / filename

    if not path.exists():
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


data = {
    name: load_data(filename)
    for name, filename in FILES.items()
}


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def find_column(df, candidates):
    if df is None or df.empty:
        return None

    lookup = {
        str(col).lower().strip().replace(" ", "_"): col
        for col in df.columns
    }

    for candidate in candidates:
        key = candidate.lower().strip().replace(" ", "_")
        if key in lookup:
            return lookup[key]

    return None


def numeric_series(df, candidates):
    col = find_column(df, candidates)

    if col is None:
        return None

    return pd.to_numeric(df[col], errors="coerce")


def component_candidates():
    return [
        "component_id", "component_code", "component",
        "item_code", "item_id", "material_code",
        "material_id", "part_number", "part_id"
    ]


def shortage_candidates():
    return [
        "shortage_qty", "net_shortage",
        "material_shortage", "shortage_quantity",
        "shortage"
    ]


def coverage_candidates():
    return [
        "material_coverage_percent",
        "coverage_percent",
        "material_coverage",
        "coverage"
    ]


def display_dataset(df, title):
    st.markdown(f"### {title}")

    if df is None or df.empty:
        st.info("No data available.")
        return

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )


def quality_report(df):
    return {
        "Records": len(df),
        "Columns": len(df.columns),
        "Missing Cells": int(df.isna().sum().sum()),
        "Duplicate Rows": int(df.duplicated().sum())
    }


def show_quality(df):
    q = quality_report(df)

    a, b, c, d = st.columns(4)

    a.metric("Records", f"{q['Records']:,}")
    b.metric("Columns", f"{q['Columns']:,}")
    c.metric("Missing Cells", f"{q['Missing Cells']:,}")
    d.metric("Duplicate Rows", f"{q['Duplicate Rows']:,}")

    quality = pd.DataFrame({
        "Column": df.columns,
        "Missing Values": df.isna().sum().values,
        "Missing Percentage": (
            df.isna().mean().values * 100
        ).round(2)
    })

    st.markdown("#### Column-wise Data Quality")
    st.dataframe(
        quality,
        use_container_width=True,
        hide_index=True
    )


def read_uploaded_file(uploaded_file):
    file_bytes = uploaded_file.getvalue()
    filename = uploaded_file.name.lower()

    if filename.endswith(".csv"):
        return pd.read_csv(BytesIO(file_bytes))

    if filename.endswith(".xlsx"):
        return pd.read_excel(BytesIO(file_bytes))

    raise ValueError("Only CSV and XLSX files are supported.")


def risk_status(shortage=None, coverage=None):
    if shortage is not None and pd.notna(shortage):
        if shortage > 0:
            return "HIGH RISK", RED
        return "NO IDENTIFIED SHORTAGE", GREEN

    if coverage is not None and pd.notna(coverage):
        if coverage < 80:
            return "HIGH RISK", RED
        if coverage < 100:
            return "MEDIUM RISK", AMBER
        return "NO IDENTIFIED RISK", GREEN

    return "NOT ASSESSED", "#6C757D"


def show_risk_summary(shortages):
    values = pd.to_numeric(
        shortages, errors="coerce"
    ).dropna()

    if values.empty:
        st.info("No valid shortage information is available.")
        return

    high = int((values > 0).sum())
    no_risk = int((values == 0).sum())

    a, b = st.columns(2)
    a.metric("Records with Shortage", high)
    b.metric("Records with No Identified Shortage", no_risk)

    fig = go.Figure(data=[
        go.Pie(
            labels=[
                "Shortage identified",
                "No identified shortage"
            ],
            values=[high, no_risk],
            marker=dict(colors=[RED, GREEN]),
            hole=0.55
        )
    ])

    fig.update_layout(
        title="Material Shortage Distribution",
        height=350
    )

    st.plotly_chart(fig, use_container_width=True)


def analyse_file(df, title):
    if df is None or df.empty:
        st.warning("No records available for analysis.")
        return

    st.subheader(f"{title} – Visual Data Analysis")

    show_quality(df)
    st.divider()

    numeric_columns = df.select_dtypes(
        include="number"
    ).columns.tolist()

    if numeric_columns:
        selected_column = st.selectbox(
            f"Select a numerical variable in {title}",
            numeric_columns,
            key=f"numeric_{title}"
        )

        fig = px.histogram(
            df,
            x=selected_column,
            title=f"{selected_column} Distribution",
            color_discrete_sequence=[BLUE]
        )

        st.plotly_chart(fig, use_container_width=True)

    st.subheader("Data Preview")
    st.dataframe(
        df.head(100),
        use_container_width=True,
        hide_index=True
    )


def get_component_ids(frames):
    ids = set()

    for df in frames:
        if df is None or df.empty:
            continue

        col = find_column(df, component_candidates())

        if col:
            values = (
                df[col]
                .dropna()
                .astype(str)
                .str.strip()
            )
            ids.update(v for v in values if v)

    return ids


def show_uploaded_side(frames, label):
    if not frames:
        st.info(f"No {label} files uploaded yet.")
        return

    for filename, df in frames.items():
        with st.expander(
            f"{filename} — {len(df):,} records",
            expanded=True
        ):
            analyse_file(df, filename)


# ==========================================================
# SIDEBAR NAVIGATION
# ==========================================================

st.sidebar.title("🏭 PLM–ERP Intelligence")

page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Dashboard",
        "Material Planning & MRP",
        "Engineering Change Impact",
        "Procurement Recommendations",
        "Supplier Performance",
        "PLM & ERP File Upload",
        "Technical Data Explorer",
        "About Project"
    ]
)

st.sidebar.divider()
st.sidebar.caption("Manufacturing Decision Support")
st.sidebar.caption("Developed by TEJESHWINI KALEKAR")


# ==========================================================
# HEADER
# ==========================================================

st.title("🏭 PLM–ERP INTELLIGENCE")
st.subheader("Integrated Manufacturing Decision Support Dashboard")

st.caption(
    "Material Planning | Engineering Change Impact | "
    "Procurement Prioritization | Supplier Performance"
)

st.markdown("**Developed by TEJESHWINI KALEKAR**")
st.divider()


# ==========================================================
# 1. EXECUTIVE DASHBOARD
# ==========================================================

if page == "Executive Dashboard":

    st.header("Executive Overview")

    inventory = data["ERP Inventory"]
    mrp = data["MRP Results"]
    components = data["Component Master"]
    changes = data["Engineering Changes"]

    shortage_col = find_column(
        mrp, shortage_candidates()
    )

    if shortage_col:
        shortage_values = pd.to_numeric(
            mrp[shortage_col], errors="coerce"
        )
        valid_shortages = shortage_values.dropna()
        shortage_count = int((valid_shortages > 0).sum())
        shortage_total = float(
            valid_shortages.clip(lower=0).sum()
        )
    else:
        valid_shortages = pd.Series(dtype=float)
        shortage_count = None
        shortage_total = None

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Components", f"{len(components):,}")
    c2.metric(
        "Shortage Records",
        f"{shortage_count:,}" if shortage_count is not None else "N/A"
    )
    c3.metric(
        "Total Material Shortage",
        f"{shortage_total:,.0f}" if shortage_total is not None else "N/A"
    )
    c4.metric("Engineering Changes", f"{len(changes):,}")

    st.divider()
    st.subheader("Material Risk Overview")

    if not mrp.empty and shortage_col:

        chart_data = mrp.copy()
        chart_data[shortage_col] = pd.to_numeric(
            chart_data[shortage_col], errors="coerce"
        )

        component_col = find_column(
            chart_data, component_candidates()
        )

        if component_col:
            summary = (
                chart_data
                .dropna(subset=[shortage_col])
                .groupby(component_col)[shortage_col]
                .sum()
                .reset_index()
            )

            summary = summary[
                summary[shortage_col] > 0
            ]

            if not summary.empty:
                fig = px.bar(
                    summary,
                    x=component_col,
                    y=shortage_col,
                    color=shortage_col,
                    color_continuous_scale=["#F5B7B1", RED],
                    title="Material Shortage by Component",
                    text_auto=True
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )
            else:
                st.success(
                    "No positive material shortages were identified."
                )
        else:
            st.info(
                "A component identifier was not found for grouping."
            )

        st.subheader("Risk Classification")
        show_risk_summary(valid_shortages)

    else:
        st.info(
            "MRP shortage information is unavailable. "
            "Risk has not been assessed."
        )

    st.subheader("Inventory Snapshot")
    display_dataset(inventory, "ERP Inventory Data")


# ==========================================================
# 2. MATERIAL PLANNING AND MRP
# ==========================================================

elif page == "Material Planning & MRP":

    st.header("Material Planning and MRP Analysis")

    mrp = data["MRP Results"].copy()

    if mrp.empty:
        st.warning("MRP data is not available.")
    else:

        revision_col = find_column(
            mrp, ["bom_revision", "revision", "bom_version"]
        )

        if revision_col:
            revisions = ["All"] + sorted(
                mrp[revision_col]
                .dropna()
                .astype(str)
                .unique()
                .tolist()
            )

            selected_revision = st.selectbox(
                "Select BOM Revision",
                revisions
            )

            if selected_revision != "All":
                mrp = mrp[
                    mrp[revision_col].astype(str)
                    == selected_revision
                ]

        shortage_col = find_column(
            mrp, shortage_candidates()
        )

        coverage_col = find_column(
            mrp, coverage_candidates()
        )

        a, b, c = st.columns(3)

        a.metric("MRP Records", f"{len(mrp):,}")

        if shortage_col:
            shortages = pd.to_numeric(
                mrp[shortage_col], errors="coerce"
            )

            a_count = int((shortages > 0).sum())
            b.metric("Shortage Records", f"{a_count:,}")
            c.metric(
                "Total Shortage",
                f"{shortages.clip(lower=0).sum():,.0f}"
            )
        else:
            b.metric("Shortage Records", "Not available")
            c.metric("Total Shortage", "Not available")

        if shortage_col:
            st.subheader("Shortage Analysis")

            chart = mrp.copy()
            chart[shortage_col] = pd.to_numeric(
                chart[shortage_col], errors="coerce"
            )

            component_col = find_column(
                chart, component_candidates()
            )

            if component_col:
                fig = px.bar(
                    chart,
                    x=component_col,
                    y=shortage_col,
                    color=shortage_col,
                    color_continuous_scale=["#F5B7B1", RED],
                    title="MRP Shortage by Component"
                )
                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        if coverage_col:
            st.subheader("Material Coverage")

            coverage = pd.to_numeric(
                mrp[coverage_col], errors="coerce"
            )

            coverage_df = pd.DataFrame({
                "Coverage (%)": coverage
            }).dropna()

            if not coverage_df.empty:
                fig = px.histogram(
                    coverage_df,
                    x="Coverage (%)",
                    title="Material Coverage Distribution",
                    color_discrete_sequence=[PURPLE]
                )
                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

        st.subheader("MRP Records")
        display_dataset(mrp, "Filtered MRP Results")


# ==========================================================
# 3. ENGINEERING CHANGE IMPACT
# ==========================================================

elif page == "Engineering Change Impact":

    st.header("Engineering Change Impact Analysis")

    changes = data["Engineering Changes"]
    impact = data["Engineering Change Impact"]
    history = data["BOM Revision History"]

    a, b, c = st.columns(3)

    a.metric("Engineering Changes", f"{len(changes):,}")
    b.metric("Impact Records", f"{len(impact):,}")
    c.metric("BOM Revision History", f"{len(history):,}")

    st.divider()

    display_dataset(changes, "Engineering Change Records")
    display_dataset(impact, "Engineering Change Impact Records")
    display_dataset(history, "BOM Revision History")

    if not impact.empty:
        numeric_cols = impact.select_dtypes(
            include="number"
        ).columns.tolist()

        if numeric_cols:
            selected = st.selectbox(
                "Select impact variable",
                numeric_cols,
                key="impact_variable"
            )

            fig = px.bar(
                impact,
                y=selected,
                title=f"Engineering Change Impact – {selected}",
                color_discrete_sequence=[AMBER]
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    st.info(
        "This section displays the available engineering-change "
        "and BOM impact records. The accuracy of impact calculations "
        "depends on the fields contained in the dataset."
    )


# ==========================================================
# 4. PROCUREMENT RECOMMENDATIONS
# ==========================================================

elif page == "Procurement Recommendations":

    st.header("Procurement Recommendations")

    recommendations = data["Procurement Recommendations"]
    purchase_orders = data["Purchase Orders"]

    a, b = st.columns(2)

    a.metric(
        "Procurement Recommendation Records",
        f"{len(recommendations):,}"
    )
    b.metric(
        "Purchase Order Records",
        f"{len(purchase_orders):,}"
    )

    display_dataset(
        recommendations,
        "Procurement Recommendations"
    )

    display_dataset(
        purchase_orders,
        "Purchase Order Records"
    )

    if not recommendations.empty:

        numeric_cols = recommendations.select_dtypes(
            include="number"
        ).columns.tolist()

        if numeric_cols:
            selected = st.selectbox(
                "Select procurement variable",
                numeric_cols,
                key="procurement_variable"
            )

            fig = px.histogram(
                recommendations,
                x=selected,
                title=f"{selected} Distribution",
                color_discrete_sequence=[BLUE]
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    st.info(
        "Recommendations shown here are those contained in the "
        "loaded dataset. They are not live purchase orders."
    )


# ==========================================================
# 5. SUPPLIER PERFORMANCE
# ==========================================================

elif page == "Supplier Performance":

    st.header("Supplier Performance Analysis")

    suppliers = data["Supplier Master"]
    performance = data["Supplier Performance"]

    a, b = st.columns(2)

    a.metric("Supplier Records", f"{len(suppliers):,}")
    b.metric("Performance Records", f"{len(performance):,}")

    display_dataset(suppliers, "Supplier Master")
    display_dataset(performance, "Supplier Performance")

    if not performance.empty:

        numeric_cols = performance.select_dtypes(
            include="number"
        ).columns.tolist()

        if numeric_cols:
            selected = st.selectbox(
                "Select supplier performance variable",
                numeric_cols,
                key="supplier_variable"
            )

            fig = px.bar(
                performance,
                x=performance.columns[0],
                y=selected,
                title=f"Supplier Analysis – {selected}",
                color_discrete_sequence=[PURPLE]
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    st.info(
        "Supplier performance visualisations depend on the "
        "available supplier records and performance indicators."
    )


# ==========================================================
# 6. PLM AND ERP FILE UPLOAD
# ==========================================================

elif page == "PLM & ERP File Upload":

    st.header("PLM & ERP Data Upload Centre")

    st.write(
        "Upload PLM and ERP CSV or Excel files for separate "
        "data-quality inspection, visual analysis and preliminary "
        "component matching."
    )

    st.warning(
        "Use synthetic or anonymised files for demonstration. "
        "Uploaded files are held in the current app session and "
        "are not automatically connected to live PLM or ERP systems."
    )

    if "uploaded_plm_frames" not in st.session_state:
        st.session_state.uploaded_plm_frames = {}

    if "uploaded_erp_frames" not in st.session_state:
        st.session_state.uploaded_erp_frames = {}

    tab1, tab2, tab3 = st.tabs([
        "PLM Upload",
        "ERP Upload",
        "Combined PLM–ERP Analysis"
    ])

    with tab1:

        st.subheader("Upload PLM Files")

        plm_files = st.file_uploader(
            "Select PLM CSV or XLSX files",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="plm_upload"
        )

        if plm_files:
            frames = {}

            for uploaded in plm_files:
                try:
                    frames[uploaded.name] = read_uploaded_file(
                        uploaded
                    )
                except Exception as error:
                    st.error(
                        f"Could not read {uploaded.name}: {error}"
                    )

            st.session_state.uploaded_plm_frames = frames

        show_uploaded_side(
            st.session_state.uploaded_plm_frames,
            "PLM"
        )

    with tab2:

        st.subheader("Upload ERP Files")

        erp_files = st.file_uploader(
            "Select ERP CSV or XLSX files",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="erp_upload"
        )

        if erp_files:
            frames = {}

            for uploaded in erp_files:
                try:
                    frames[uploaded.name] = read_uploaded_file(
                        uploaded
                    )
                except Exception as error:
                    st.error(
                        f"Could not read {uploaded.name}: {error}"
                    )

            st.session_state.uploaded_erp_frames = frames

        show_uploaded_side(
            st.session_state.uploaded_erp_frames,
            "ERP"
        )

    with tab3:

        st.subheader("Combined PLM–ERP Component Matching")

        plm_frames = list(
            st.session_state.uploaded_plm_frames.values()
        )

        erp_frames = list(
            st.session_state.uploaded_erp_frames.values()
        )

        if not plm_frames or not erp_frames:
            st.info(
                "Upload at least one PLM file and one ERP file "
                "to perform preliminary matching."
            )
        else:

            plm_ids = get_component_ids(plm_frames)
            erp_ids = get_component_ids(erp_frames)

            matched = plm_ids.intersection(erp_ids)
            plm_only = plm_ids.difference(erp_ids)
            erp_only = erp_ids.difference(plm_ids)

            total_unique = len(plm_ids.union(erp_ids))

            match_rate = (
                len(matched) / len(plm_ids) * 100
                if plm_ids else 0
            )

            a, b, c, d = st.columns(4)

            a.metric("PLM Component IDs", f"{len(plm_ids):,}")
            b.metric("ERP Component IDs", f"{len(erp_ids):,}")
            c.metric("Matched IDs", f"{len(matched):,}")
            d.metric("PLM Match Rate", f"{match_rate:.1f}%")

            st.divider()

            if total_unique == 0:
                st.warning(
                    "No recognised component identifier column "
                    "was found in the uploaded files."
                )
            else:
                fig = go.Figure(data=[
                    go.Pie(
                        labels=[
                            "Matched IDs",
                            "PLM only",
                            "ERP only"
                        ],
                        values=[
                            len(matched),
                            len(plm_only),
                            len(erp_only)
                        ],
                        hole=0.55,
                        marker=dict(
                            colors=[GREEN, AMBER, RED]
                        )
                    )
                ])

                fig.update_layout(
                    title="PLM–ERP Component Identifier Matching",
                    height=400
                )

                st.plotly_chart(
                    fig,
                    use_container_width=True
                )

                left, right = st.columns(2)

                with left:
                    st.markdown("#### PLM IDs without ERP match")
                    st.write(
                        sorted(plm_only)[:200]
                        if plm_only else "All identified PLM IDs matched."
                    )

                with right:
                    st.markdown("#### ERP IDs without PLM match")
                    st.write(
                        sorted(erp_only)[:200]
                        if erp_only else "All identified ERP IDs matched."
                    )

                st.caption(
                    "Matching uses exact component identifier values. "
                    "It does not yet validate BOM quantities, inventory "
                    "balances, purchase orders or engineering-change "
                    "driven shortages."
                )

    st.divider()

    if st.button("Clear uploaded files"):
        st.session_state.uploaded_plm_frames = {}
        st.session_state.uploaded_erp_frames = {}
        st.rerun()


# ==========================================================
# 7. TECHNICAL DATA EXPLORER
# ==========================================================

elif page == "Technical Data Explorer":

    st.header("Technical Data Explorer")

    available = {
        name: df
        for name, df in data.items()
        if not df.empty
    }

    if not available:
        st.warning("No project datasets were found.")
    else:

        selected_name = st.selectbox(
            "Select dataset",
            list(available.keys())
        )

        selected_df = available[selected_name]

        st.subheader(selected_name)
        show_quality(selected_df)

        st.divider()

        st.subheader("Dataset Preview")

        st.dataframe(
            selected_df,
            use_container_width=True,
            hide_index=True
        )

        st.download_button(
            "Download selected dataset",
            data=selected_df.to_csv(index=False).encode("utf-8"),
            file_name=f"{selected_name.lower().replace(' ', '_')}.csv",
            mime="text/csv"
        )


# ==========================================================
# 8. ABOUT PROJECT
# ==========================================================

elif page == "About Project":

    st.header("About the Project")

    st.markdown("""
    ## PLM–ERP Intelligence Dashboard

    This dashboard is a manufacturing decision-support
    demonstration focused on connecting Product Lifecycle
    Management (PLM) information with Enterprise Resource
    Planning (ERP) information.

    ### Project Objectives

    - Visualise product and component information.
    - Inspect engineering BOM revisions.
    - Examine material planning and shortage records.
    - Present engineering change impact information.
    - Display procurement and supplier performance data.
    - Support preliminary PLM–ERP component identifier matching.

    ### Technology Stack

    | Area | Technology |
    |---|---|
    | PLM context | Dassault Systèmes 3DEXPERIENCE |
    | ERP context | ERPNext |
    | Dashboard | Streamlit |
    | Data processing | Python and Pandas |
    | Visualisation | Plotly |
    | Repository | GitHub |

    ### Data and Implementation Scope

    The dashboard currently uses project demonstration datasets
    and supports manual CSV/XLSX file inspection.

    Uploaded files are analysed within the dashboard session.
    The upload workflow does not yet automatically transform
    uploaded PLM and ERP files into a unified live MRP system.

    Live API connectivity, automated data synchronisation and
    production deployment are further development stages.

    ### Developed by

    **TEJESHWINI KALEKAR**
    """)


# ==========================================================
# FOOTER
# ==========================================================

st.divider()

st.caption(
    "PLM–ERP Intelligence Dashboard | "
    "Developed by TEJESHWINI KALEKAR"
)
