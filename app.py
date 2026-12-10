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

# Professional colour palette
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
div[data-testid="stAlert"] {
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# ==========================================================
# DATA LOADING
# ==========================================================

@st.cache_data
def load_data(filename):
    path = DATA_DIR / filename

    if path.exists():
        try:
            return pd.read_csv(path)
        except Exception:
            return pd.DataFrame()

    return pd.DataFrame()


files = {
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

data = {
    name: load_data(filename)
    for name, filename in files.items()
}


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def find_column(df, candidates):
    if df.empty:
        return None

    lookup = {
        str(col).lower().strip().replace(" ", "_"): col
        for col in df.columns
    }

    for name in candidates:
        key = name.lower().strip().replace(" ", "_")
        if key in lookup:
            return lookup[key]

    return None


def numeric_series(df, candidates):
    col = find_column(df, candidates)

    if col is None:
        return None

    return pd.to_numeric(df[col], errors="coerce")


def display_dataset(df, title):
    st.markdown(f"### {title}")

    if df.empty:
        st.info("No data available.")
        return

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )


def metric_card(label, value):
    st.metric(label, value)


def read_uploaded_file(uploaded_file):
    file_bytes = uploaded_file.getvalue()

    if uploaded_file.name.lower().endswith(".csv"):
        return pd.read_csv(BytesIO(file_bytes))

    if uploaded_file.name.lower().endswith(".xlsx"):
        return pd.read_excel(BytesIO(file_bytes))

    raise ValueError("Only CSV and XLSX files are supported.")


def combine_uploaded_files(uploaded_files):
    frames = []

    for uploaded_file in uploaded_files:
        try:
            df = read_uploaded_file(uploaded_file)

            if not df.empty:
                df = df.copy()
                df["_source_file"] = uploaded_file.name
                frames.append(df)

        except Exception as error:
            st.error(f"{uploaded_file.name}: {error}")

    if not frames:
        return pd.DataFrame()

    return pd.concat(frames, ignore_index=True, sort=False)


def quality_report(df):
    return {
        "Records": len(df),
        "Columns": len(df.columns),
        "Missing cells": int(df.isna().sum().sum()),
        "Duplicate rows": int(df.duplicated().sum())
    }


def show_quality(df):
    q = quality_report(df)

    a, b, c, d = st.columns(4)
    a.metric("Records", f"{q['Records']:,}")
    b.metric("Columns", f"{q['Columns']:,}")
    c.metric("Missing Cells", f"{q['Missing cells']:,}")
    d.metric("Duplicate Rows", f"{q['Duplicate rows']:,}")

    quality = pd.DataFrame({
        "Column": df.columns,
        "Missing Values": df.isna().sum().values,
        "Missing Percentage": (
            df.isna().mean().values * 100
        ).round(2)
    })

    st.dataframe(
        quality,
        use_container_width=True,
        hide_index=True
    )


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
    if shortages.empty:
        st.info("No recognised risk information is available.")
        return

    high = int((shortages > 0).sum())
    no_risk = int((shortages == 0).sum())

    a, b = st.columns(2)

    a.metric("Shortage / Risk Records", high)
    b.metric("No Identified Shortage", no_risk)

    fig = go.Figure(data=[
        go.Pie(
            labels=["Risk identified", "No identified shortage"],
            values=[high, no_risk],
            marker=dict(colors=[RED, GREEN]),
            hole=0.55
        )
    ])

    fig.update_layout(
        title="Material Risk Distribution",
        height=350
    )

    st.plotly_chart(fig, use_container_width=True)


def analyse_file(df, category):
    if df.empty:
        st.warning("No records available for analysis.")
        return

    st.subheader(f"{category} – Visual Data Analysis")

    show_quality(df)

    st.divider()

    numeric_columns = df.select_dtypes(
        include="number"
    ).columns.tolist()

    if numeric_columns:
        st.subheader("Numerical Data Distribution")

        selected_column = st.selectbox(
            f"Select {category} numerical variable",
            numeric_columns,
            key=f"{category}_numeric"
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


def component_candidates():
    return [
        "component_id", "component_code", "component",
        "item_code", "item_id", "material_code",
        "material_id", "part_number", "part_id"
    ]


def shortage_candidates():
    return [
        "shortage_qty", "net_shortage",
        "material_shortage", "shortage_quantity"
    ]


def coverage_candidates():
    return [
        "material_coverage_percent",
        "coverage_percent",
        "material_coverage"
    ]


def get_combined_risk(mrp_df, inventory_df):
    if not mrp_df.empty:
        shortage_col = find_column(
            mrp_df, shortage_candidates()
        )

        if shortage_col:
            result = mrp_df.copy()
            result[shortage_col] = pd.to_numeric(
                result[shortage_col], errors="coerce"
            ).fillna(0)

            result["Risk Status"] = result[shortage_col].apply(
                lambda x: "HIGH RISK" if x > 0
                else "NO IDENTIFIED SHORTAGE"
            )

            return result

    return pd.DataFrame()


# ==========================================================
# SIDEBAR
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
st.sidebar.caption("Developed by TEJESHWNI KALEKAR")


# ==========================================================
# HEADER
# ==========================================================

st.title("🏭 PLM–ERP INTELLIGENCE")
st.subheader("Integrated Manufacturing Decision Support Dashboard")

st.caption(
    "Material Planning | Engineering Change Impact | "
    "Procurement Prioritization | Supplier Performance"
)

st.markdown("**Developed by TEJESHWNI KALEKAR**")

st.divider()


# ==========================================================
# EXECUTIVE DASHBOARD
# ==========================================================

if page == "Executive Dashboard":

    st.header("Executive Overview")

    inventory = data["ERP Inventory"]
    mrp = data["MRP Results"]
    components = data["Component Master"]
    changes = data["Engineering Changes"]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Components",
        f"{len(components):,}"
    )

    shortage_col = find_column(mrp, shortage_candidates())

    if shortage_col and not mrp.empty:
        shortage = pd.to_numeric(
            mrp[shortage_col], errors="coerce"
        ).fillna(0)

        shortage_count = int((shortage > 0).sum())
        shortage_total = shortage.sum()
    else:
        shortage_count = 0
        shortage_total = 0

    c2.metric("Shortage Records", f"{shortage_count:,}")
    c3.metric("Total Material Shortage", f"{shortage_total:,.0f}")
    c4.metric("Engineering Changes", f"{len(changes):,}")

    st.divider()

    st.subheader("Material Risk Overview")

    if not mrp.empty and shortage_col:

        chart_data = mrp.copy()

        chart_data[shortage_col] = pd.to_numeric(
            chart_data[shortage_col], errors="coerce"
        ).fillna(0)

        component_col = find_column(
            chart_data, component_candidates()
        )

        if component_col:

            summary = (
                chart_data.groupby(component_col)[shortage_col]
                .sum()
                .reset_index()
            )

            summary = summary[summary[shortage_col] > 0]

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
                    "No material shortages identified in the MRP data."
                )

    else:
        st.info("MRP shortage data is not available.")

    st.subheader("Risk Classification")

    if not mrp.empty and shortage_col:

        risk_values = pd.to_numeric(
            mrp[shortage_col], errors="coerce"
        ).fillna(0)

        show_risk_summary(risk_values)

    st.subheader("Inventory Snapshot")
    display_dataset(inventory, "ERP Inventory Data")


# ==========================================================
# MATERIAL PLANNING AND MRP
# ==========================================================

elif page == "Material Planning & MRP":

    st.header("Material Planning and MRP Analysis")

    mrp = data["MRP Results"]

    if not mrp.empty:

        revision_col = find_column(
            mrp, ["bom_revision", "revision", "bom_version"]
        )

        if revision_col:

            revisions = ["All"] + sorted(
                mrp[revision_col].dropna().astype(str).unique()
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

        shortage_col = find_column(mrp, shortage_candidates())
        coverage_col = find
