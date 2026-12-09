
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="PLM-ERP Intelligence Dashboard",
    page_icon="🏭",
    layout="wide"
)

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "datasets"

st.markdown("""
<style>
.main {
    background-color: #f7f9fc;
}
.block-container {
    padding-top: 1.5rem;
}
[data-testid="stMetric"] {
    background-color: white;
    border: 1px solid #e5eaf2;
    padding: 15px;
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------
# DATA LOADING
# --------------------------------------------------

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


# --------------------------------------------------
# HELPER FUNCTIONS
# --------------------------------------------------

def find_column(df, possible_names):
    if df.empty:
        return None

    lookup = {str(col).lower().replace(" ", "_"): col for col in df.columns}

    for name in possible_names:
        key = name.lower().replace(" ", "_")
        if key in lookup:
            return lookup[key]

    return None


def display_dataset(df, title):
    st.markdown(f"#### {title}")

    if df.empty:
        st.info("No data available.")
        return

    st.dataframe(df, use_container_width=True, hide_index=True)


def show_metric(df, candidates, label, format_type="number"):
    col = find_column(df, candidates)

    if col is None or df.empty:
        st.metric(label, "N/A")
        return

    values = pd.to_numeric(df[col], errors="coerce").dropna()

    if values.empty:
        st.metric(label, "N/A")
    elif format_type == "percent":
        st.metric(label, f"{values.mean():.1f}%")
    else:
        st.metric(label, f"{values.sum():,.0f}")


# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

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

st.sidebar.caption("Data Source: Synthetic Demonstration Dataset")
st.sidebar.caption("Developed by Tejeshwini")


# --------------------------------------------------
# HEADER
# --------------------------------------------------

st.title("PLM–ERP INTELLIGENCE")
st.subheader("Manufacturing Intelligence Dashboard")

st.caption(
    "Material Planning | Engineering Change Impact | "
    "Procurement Prioritization | Supplier Performance"
)

st.markdown("**Developed by Tejeshwini**")
st.divider()


# --------------------------------------------------
# EXECUTIVE DASHBOARD
# --------------------------------------------------

if page == "Executive Dashboard":

    st.header("Executive Overview")

    inventory = data["ERP Inventory"]
    mrp = data["MRP Results"]
    components = data["Component Master"]
    changes = data["Engineering Changes"]

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Components",
        len(components) if not components.empty else 0
    )

    shortage_col = find_column(
        mrp,
        ["shortage_qty", "net_shortage", "material_shortage"]
    )

    if shortage_col:
        shortage_values = pd.to_numeric(
            mrp[shortage_col], errors="coerce"
        ).fillna(0)

        shortage_count = int((shortage_values > 0).sum())
        shortage_total = shortage_values.sum()
    else:
        shortage_count = 0
        shortage_total = 0

    c2.metric("Shortage Records", shortage_count)
    c3.metric("Total Material Shortage", f"{shortage_total:,.0f}")
    c4.metric(
        "Engineering Changes",
        len(changes) if not changes.empty else 0
    )

    st.divider()

    st.subheader("Material Risk Overview")

    if not mrp.empty and shortage_col:

        chart_data = mrp.copy()
        chart_data[shortage_col] = pd.to_numeric(
            chart_data[shortage_col], errors="coerce"
        ).fillna(0)

        component_col = find_column(
            chart_data,
            ["component_id", "component", "component_code", "item_code"]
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
                    title="Material Shortage by Component",
                    text_auto=True
                )
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.success("No material shortages detected in the MRP data.")
        else:
            st.info("Component identification column not found.")

    else:
        st.info("MRP shortage data is not available.")

    st.subheader("Inventory Snapshot")
    display_dataset(inventory, "ERP Inventory Data")


# --------------------------------------------------
# MATERIAL PLANNING AND MRP
# --------------------------------------------------

elif page == "Material Planning & MRP":

    st.header("Material Planning and MRP Analysis")

    mrp = data["MRP Results"]

    if not mrp.empty:

        revision_col = find_column(
            mrp,
            ["bom_revision", "revision", "bom_version"]
        )

        if revision_col:
            revisions = ["All"] + sorted(
                mrp[revision_col].dropna().astype(str).unique().tolist()
            )

            selected_revision = st.selectbox(
                "Select BOM Revision",
                revisions
            )

            if selected_revision != "All":
                mrp = mrp[
                    mrp[revision_col].astype(str) == selected_revision
                ]

        shortage_col = find_column(
            mrp,
            ["shortage_qty", "net_shortage", "material_shortage"]
        )

        coverage_col = find_column(
            mrp,
            ["material_coverage_percent", "coverage_percent",
             "material_coverage"]
        )

        a, b, c = st.columns(3)

        a.metric("MRP Records", len(mrp))

        if shortage_col:
            shortage = pd.to_numeric(
                mrp[shortage_col], errors="coerce"
            ).fillna(0)

            a_count = int((shortage > 0).sum())
            b.metric("Shortage Records", a_count)
            c.metric("Total Shortage", f"{shortage.sum():,.0f}")
        else:
            b.metric("Shortage Records", "N/A")
            c.metric("Total Shortage", "N/A")

        if coverage_col:
            coverage = pd.to_numeric(
                mrp[coverage_col], errors="coerce"
            ).dropna()

            if not coverage.empty:
                st.metric(
                    "Average Material Coverage",
                    f"{coverage.mean():.1f}%"
                )

        st.divider()

        if shortage_col:
            chart = mrp.copy()
            chart[shortage_col] = pd.to_numeric(
                chart[shortage_col], errors="coerce"
            ).fillna(0)

            component_col = find_column(
                chart,
                ["component_id", "component", "component_code"]
            )

            if component_col:
                fig = px.bar(
                    chart,
                    x=component_col,
                    y=shortage_col,
                    title="MRP Shortage Analysis",
                    color=shortage_col
                )
                st.plotly_chart(fig, use_container_width=True)

        display_dataset(mrp, "MRP Results")

    else:
        st.warning("MRP results are not available.")


# --------------------------------------------------
# ENGINEERING CHANGE IMPACT
# --------------------------------------------------

elif page == "Engineering Change Impact":

    st.header("Engineering Change Impact Analysis")

    changes = data["Engineering Changes"]
    impact = data["Engineering Change Impact"]

    st.subheader("Engineering Change Orders")
    display_dataset(changes, "Engineering Changes")

    st.divider()

    st.subheader("Material Impact of Engineering Changes")
    display_dataset(impact, "Engineering Change Impact")

    if not impact.empty:

        numeric_columns = impact.select_dtypes(
            include="number"
        ).columns.tolist()

        if numeric_columns:

            selected_metric = st.selectbox(
                "Select impact metric",
                numeric_columns
            )

            fig = px.bar(
                impact,
                y=selected_metric,
                title=f"Engineering Change Impact: {selected_metric}"
            )

            st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# PROCUREMENT RECOMMENDATIONS
# --------------------------------------------------

elif page == "Procurement Recommendations":

    st.header("Procurement Recommendations")

    procurement = data["Procurement Recommendations"]
    purchase_orders = data["Purchase Orders"]

    st.subheader("Recommended Procurement Actions")
    display_dataset(procurement, "Procurement Recommendations")

    st.divider()

    st.subheader("Purchase Order Information")
    display_dataset(purchase_orders, "Purchase Orders")


# --------------------------------------------------
# SUPPLIER PERFORMANCE
# --------------------------------------------------

elif page == "Supplier Performance":

    st.header("Supplier Performance Analysis")

    suppliers = data["Supplier Master"]
    performance = data["Supplier Performance"]

    st.subheader("Supplier Information")
    display_dataset(suppliers, "Supplier Master")

    st.divider()

    st.subheader("Supplier Performance Indicators")
    display_dataset(performance, "Supplier Performance")

    if not performance.empty:

        numeric_columns = performance.select_dtypes(
            include="number"
        ).columns.tolist()

        if numeric_columns:

            selected_metric = st.selectbox(
                "Choose performance indicator",
                numeric_columns
            )

            fig = px.bar(
                performance,
                x=performance.columns[0],
                y=selected_metric,
                title=f"Supplier Comparison: {selected_metric}"
            )

            st.plotly_chart(fig, use_container_width=True)


# --------------------------------------------------
# PLM AND ERP FILE UPLOAD CENTRE
# --------------------------------------------------

elif page == "PLM & ERP File Upload":

    st.header("📂 PLM & ERP File Upload Centre")

    st.write(
        "Upload data exported from your PLM and ERP systems. "
        "The dashboard will inspect the files and display their "
        "structure and data quality."
    )

    st.info(
        "Supported formats: CSV and Excel (.xlsx). "
        "This initial upload feature previews and checks uploaded "
        "files. It does not yet update MRP or engineering change "
        "calculations automatically."
    )

    st.warning(
        "Use synthetic or anonymized data for now. "
        "The app code does not save uploaded files to GitHub or "
        "permanent application storage, but uploads should still "
        "be treated as sensitive."
    )

    plm_tab, erp_tab = st.tabs(
        ["🔵 PLM File Upload", "🟢 ERP File Upload"]
    )

    def inspect_uploaded_files(uploaded_files, category):

        if not uploaded_files:
            st.info(f"Upload your {category} files here.")
            return

        for index, uploaded_file in enumerate(uploaded_files):

            st.divider()

            st.markdown(f"### 📄 {uploaded_file.name}")

            try:

                file_bytes = uploaded_file.getvalue()

                if uploaded_file.name.lower().endswith(".csv"):
                    df = pd.read_csv(uploaded_file)

                elif uploaded_file.name.lower().endswith(".xlsx"):
                    df = pd.read_excel(uploaded_file)

                else:
                    st.error("Unsupported file format.")
                    continue

                if df.empty:
                    st.warning("This file contains no records.")
                    continue

                total_rows = len(df)
                total_columns = len(df.columns)
                missing_cells = int(df.isna().sum().sum())
                duplicate_rows = int(df.duplicated().sum())

                st.subheader("File Summary")

                m1, m2, m3, m4 = st.columns(4)

                m1.metric("Total Records", f"{total_rows:,}")
                m2.metric("Total Columns", total_columns)
                m3.metric("Missing Cells", missing_cells)
                m4.metric("Duplicate Rows", duplicate_rows)

                st.subheader("Detected Columns")
                st.write(", ".join(map(str, df.columns.tolist())))

                st.subheader("Data Preview")

                st.dataframe(
                    df.head(20),
                    use_container_width=True,
                    hide_index=True
                )

                st.subheader("Data Quality Report")

                q1, q2 = st.columns(2)

                with q1:
                    if missing_cells == 0:
                        st.success("No missing cells detected.")
                    else:
                        st.warning(
                            f"{missing_cells} missing cells detected."
                        )

                with q2:
                    if duplicate_rows == 0:
                        st.success("No duplicate records detected.")
                    else:
                        st.warning(
                            f"{duplicate_rows} duplicate records detected."
                        )

                st.download_button(
                    label="Download Inspected File",
                    data=file_bytes,
                    file_name=uploaded_file.name,
                    mime="application/octet-stream",
                    key=f"download_{category}_{index}_{uploaded_file.name}"
                )

            except Exception as error:
                st.error(f"Unable to read this file: {error}")

    with plm_tab:

        st.subheader("Upload PLM Data")

        st.caption(
            "Examples: Product Master, BOM, BOM Revision History, "
            "Engineering Change Orders and Component Data."
        )

        plm_files = st.file_uploader(
            "Choose PLM files",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="plm_upload"
        )

        inspect_uploaded_files(plm_files, "PLM")

    with erp_tab:

        st.subheader("Upload ERP Data")

        st.caption(
            "Examples: Inventory, MRP, Purchase Orders, "
            "Production Orders and Supplier Performance."
        )

        erp_files = st.file_uploader(
            "Choose ERP files",
            type=["csv", "xlsx"],
            accept_multiple_files=True,
            key="erp_upload"
        )

        inspect_uploaded_files(erp_files, "ERP")


# --------------------------------------------------
# TECHNICAL DATA EXPLORER
# --------------------------------------------------

elif page == "Technical Data Explorer":

    st.header("Technical Data Explorer")

    selected_dataset = st.selectbox(
        "Select dataset",
        list(files.keys())
    )

    selected_data = data[selected_dataset]

    if not selected_data.empty:

        st.subheader(selected_dataset)

        c1, c2, c3 = st.columns(3)

        c1.metric("Records", len(selected_data))
        c2.metric("Columns", len(selected_data.columns))
        c3.metric(
            "Missing Cells",
            int(selected_data.isna().sum().sum())
        )

        st.dataframe(
            selected_data,
            use_container_width=True,
            hide_index=True
        )

        csv_data = selected_data.to_csv(index=False).encode("utf-8")

        st.download_button(
            "Download Dataset as CSV",
            data=csv_data,
            file_name=files[selected_dataset],
            mime="text/csv"
        )

    else:
        st.warning("Selected dataset is not available.")


# --------------------------------------------------
# ABOUT PROJECT
# --------------------------------------------------

elif page == "About Project":

    st.header("About the Project")

    st.markdown("""
    ### PLM–ERP Intelligence Dashboard

    This project aims to connect Product Lifecycle Management (PLM)
    and Enterprise Resource Planning (ERP) information to support
    manufacturing decision-making.

    **Main objectives**

    - Material planning and shortage identification.
    - Engineering change impact analysis.
    - Procurement prioritization.
    - Supplier performance monitoring.
    - PLM and ERP data inspection.

    **Planned system integration**

    - PLM: Dassault Systèmes 3DEXPERIENCE.
    - ERP: ERPNext.
    - Dashboard: Streamlit.
    - Data processing: Python and Pandas.

    **Current demonstration status**

    The dashboard currently uses synthetic demonstration datasets.
    Manual file upload is available for initial data inspection.
    Live PLM and ERP connectivity and automated analysis of uploaded
    data are future integration stages.
    """)

    st.divider()

    st.markdown("### Developed by Tejeshwini")


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.divider()

st.caption(
    "PLM–ERP Intelligence Dashboard | "
    "Synthetic Demonstration Data | Developed by Tejeshwini"
)
