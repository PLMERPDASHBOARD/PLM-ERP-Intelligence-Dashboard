
from pathlib import Path

import pandas as pd
import streamlit as st
import plotly.express as px

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------
st.set_page_config(
    page_title="PLM–ERP Intelligence Dashboard",
    page_icon="🏭",
    layout="wide"
)

DATA_DIR = Path(__file__).parent / "datasets"


# --------------------------------------------------
# DATA LOADING
# --------------------------------------------------
@st.cache_data
def load_data(filename):
    path = DATA_DIR / filename
    if path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()


mrp = load_data("mrp_results.csv")
inventory = load_data("erp_inventory.csv")
eco = load_data("engineering_change_impact.csv")
recommendations = load_data("procurement_recommendations.csv")
products = load_data("product_master.csv")
suppliers = load_data("supplier_performance.csv")
bom_a = load_data("plm_bom_revision_A.csv")
bom_b = load_data("plm_bom_revision_B.csv")


# --------------------------------------------------
# DASHBOARD HEADER
# --------------------------------------------------
st.title("🏭 PLM–ERP INTELLIGENCE")
st.subheader("Manufacturing Intelligence Dashboard")
st.caption(
    "Material Planning  |  Engineering Change Impact  |  Risk Prioritization"
)
st.markdown("**Developed by Tejeshwini**")
st.divider()


# --------------------------------------------------
# CHECK DATA AVAILABILITY
# --------------------------------------------------
if mrp.empty:
    st.error(
        "MRP dataset not found. Please check that the CSV files "
        "are available inside the datasets folder."
    )
    st.stop()


# --------------------------------------------------
# SIDEBAR FILTERS
# --------------------------------------------------
st.sidebar.title("Dashboard Controls")

revisions = (
    sorted(mrp["bom_revision"].dropna().unique().tolist())
    if "bom_revision" in mrp.columns
    else []
)

selected_revision = st.sidebar.selectbox(
    "BOM Revision",
    revisions,
    index=len(revisions) - 1 if revisions else 0
) if revisions else None

filtered_mrp = mrp.copy()

if selected_revision and "bom_revision" in filtered_mrp.columns:
    filtered_mrp = filtered_mrp[
        filtered_mrp["bom_revision"] == selected_revision
    ]

st.sidebar.caption("Data source: Generated PLM–ERP demonstration datasets")


# --------------------------------------------------
# KPI CALCULATIONS
# --------------------------------------------------
total_components = (
    filtered_mrp["component_id"].nunique()
    if "component_id" in filtered_mrp.columns else len(filtered_mrp)
)

shortage_rows = (
    filtered_mrp[
        filtered_mrp["mrp_status"].astype(str).str.upper() == "SHORTAGE"
    ]
    if "mrp_status" in filtered_mrp.columns
    else pd.DataFrame()
)

shortage_count = (
    shortage_rows["component_id"].nunique()
    if "component_id" in shortage_rows.columns else len(shortage_rows)
)

total_shortage = (
    pd.to_numeric(filtered_mrp["net_shortage"], errors="coerce").fillna(0).sum()
    if "net_shortage" in filtered_mrp.columns else 0
)

average_coverage = (
    pd.to_numeric(
        filtered_mrp["material_coverage_percent"], errors="coerce"
    ).mean()
    if "material_coverage_percent" in filtered_mrp.columns else 0
)

eco_count = len(eco)


# --------------------------------------------------
# KPI CARDS
# --------------------------------------------------
st.subheader("Executive Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Components Analysed", f"{total_components}")
c2.metric("Components in Shortage", f"{shortage_count}")
c3.metric("Total Material Shortage", f"{total_shortage:,.0f}")
c4.metric("Average Material Coverage", f"{average_coverage:.1f}%")

st.divider()


# --------------------------------------------------
# MATERIAL PLANNING ANALYSIS
# --------------------------------------------------
st.subheader("1. Material Planning and MRP Analysis")

left, right = st.columns(2)

with left:
    if not filtered_mrp.empty and "net_shortage" in filtered_mrp.columns:
        chart_data = filtered_mrp.copy()
        chart_data["net_shortage"] = pd.to_numeric(
            chart_data["net_shortage"], errors="coerce"
        ).fillna(0)

        chart_data = chart_data.sort_values(
            "net_shortage", ascending=False
        ).head(10)

        fig = px.bar(
            chart_data,
            x="component_id",
            y="net_shortage",
            color="mrp_status" if "mrp_status" in chart_data.columns else None,
            title="Top Components by Material Shortage",
            labels={
                "component_id": "Component",
                "net_shortage": "Shortage Quantity"
            }
        )
        st.plotly_chart(fig, use_container_width=True)

with right:
    if "material_coverage_percent" in filtered_mrp.columns:
        coverage_data = filtered_mrp.copy()
        coverage_data["material_coverage_percent"] = pd.to_numeric(
            coverage_data["material_coverage_percent"], errors="coerce"
        )

        fig = px.bar(
            coverage_data.sort_values(
                "material_coverage_percent"
            ).head(10),
            x="component_id",
            y="material_coverage_percent",
            title="Material Coverage by Component",
            labels={
                "component_id": "Component",
                "material_coverage_percent": "Coverage (%)"
            }
        )
        fig.add_hline(y=100, line_dash="dash", annotation_text="100% coverage")
        st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# ENGINEERING CHANGE IMPACT
# --------------------------------------------------
st.divider()
st.subheader("2. Engineering Change Impact Analysis")

if not eco.empty:
    if "eco_id" in eco.columns:
        st.metric("Engineering Changes Analysed", eco["eco_id"].nunique())

    if {"component_id", "additional_material_requirement"}.issubset(eco.columns):
        impact_chart = eco.copy()
        impact_chart["additional_material_requirement"] = pd.to_numeric(
            impact_chart["additional_material_requirement"],
            errors="coerce"
        ).fillna(0)

        fig = px.bar(
            impact_chart,
            x="component_id",
            y="additional_material_requirement",
            color="eco_id" if "eco_id" in impact_chart.columns else None,
            title="Additional Material Requirement Due to Engineering Changes",
            labels={
                "component_id": "Affected Component",
                "additional_material_requirement": "Additional Quantity"
            }
        )
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Engineering Change Details**")
    st.dataframe(eco, use_container_width=True, hide_index=True)
else:
    st.info("Engineering change impact data is not available.")


# --------------------------------------------------
# PROCUREMENT PRIORITIZATION
# --------------------------------------------------
st.divider()
st.subheader("3. Procurement Recommendations")

if not recommendations.empty:
    st.dataframe(
        recommendations,
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("Procurement recommendation data is not available.")


# --------------------------------------------------
# SUPPLIER PERFORMANCE
# --------------------------------------------------
st.divider()
st.subheader("4. Supplier Performance")

if not suppliers.empty:
    st.dataframe(
        suppliers,
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("Supplier performance data is not available.")


# --------------------------------------------------
# TECHNICAL DATA TABLES
# --------------------------------------------------
st.divider()
st.subheader("5. Technical Data Explorer")

tab1, tab2, tab3, tab4 = st.tabs(
    ["MRP Results", "ERP Inventory", "PLM BOM Revision A", "PLM BOM Revision B"]
)

with tab1:
    st.dataframe(filtered_mrp, use_container_width=True, hide_index=True)

with tab2:
    st.dataframe(inventory, use_container_width=True, hide_index=True)

with tab3:
    st.dataframe(bom_a, use_container_width=True, hide_index=True)

with tab4:
    st.dataframe(bom_b, use_container_width=True, hide_index=True)


# --------------------------------------------------
# PRODUCT INFORMATION
# --------------------------------------------------
if not products.empty:
    st.divider()
    st.subheader("6. Product Information")
    st.dataframe(products, use_container_width=True, hide_index=True)


# --------------------------------------------------
# FOOTER
# --------------------------------------------------
st.divider()
st.caption(
    "PLM–ERP Intelligence Dashboard | Demonstration using synthetic data"
)
st.caption("Developed by Tejeshwini")
