
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date
from pathlib import Path
import re

st.set_page_config(
    page_title="PLM-ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide"
)

# --------------------------------------------------
# THEME AND COLOURS
# --------------------------------------------------

RED = "#C62828"
AMBER = "#F9A825"
GREEN = "#2E7D32"
BLUE = "#1565C0"
DARK = "#172B4D"
GREY = "#607D8B"

st.markdown("""
<style>
.stApp { background-color: #F4F7FB; }
[data-testid="stMetric"] {
    background: white;
    border: 1px solid #D7DFEA;
    padding: 16px;
    border-radius: 12px;
}
.risk-high {
    background:#C62828; color:white; padding:8px 12px;
    border-radius:6px; font-weight:700;
}
.risk-medium {
    background:#F9A825; color:#222; padding:8px 12px;
    border-radius:6px; font-weight:700;
}
.risk-low {
    background:#2E7D32; color:white; padding:8px 12px;
    border-radius:6px; font-weight:700;
}
.risk-unknown {
    background:#607D8B; color:white; padding:8px 12px;
    border-radius:6px; font-weight:700;
}
h1, h2, h3 { color:#172B4D; }
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())

def find_column(df, candidates):
    lookup = {norm(c): c for c in df.columns}
    for candidate in candidates:
        if norm(candidate) in lookup:
            return lookup[norm(candidate)]
    for candidate in candidates:
        key = norm(candidate)
        for existing, original in lookup.items():
            if key and (key in existing or existing in key):
                return original
    return None

def parse_dates(series):
    return pd.to_datetime(series, errors="coerce", dayfirst=True)

def risk_colour(level):
    return {
        "HIGH": RED,
        "MEDIUM": AMBER,
        "LOW": GREEN,
        "UNKNOWN": GREY
    }.get(level, GREY)

def read_upload(upload):
    try:
        if upload.name.lower().endswith(".csv"):
            return pd.read_csv(upload)
        return pd.read_excel(upload)
    except Exception as e:
        st.error(f"Could not read {upload.name}: {e}")
        return None

def load_multiple(files):
    frames = []
    for file in files or []:
        df = read_upload(file)
        if df is not None:
            frames.append((file.name, df))
    return frames

def display_file_analysis(frames, heading):
    st.subheader(heading)
    if not frames:
        st.info("Upload files to view analysis.")
        return
    for name, df in frames:
        with st.expander(f"{name} — {len(df):,} rows × {len(df.columns)} columns"):
            a, b, c = st.columns(3)
            a.metric("Rows", f"{len(df):,}")
            b.metric("Columns", len(df.columns))
            c.metric("Missing cells", f"{int(df.isna().sum().sum()):,}")
            st.dataframe(df.head(100), use_container_width=True)
            numeric = df.select_dtypes(include="number")
            if not numeric.empty:
                selected = st.selectbox(
                    f"Numeric field for {name}",
                    numeric.columns,
                    key=f"num_{heading}_{name}"
                )
                fig = px.histogram(
                    df, x=selected,
                    title=f"{selected} distribution",
                    color_discrete_sequence=[BLUE]
                )
                st.plotly_chart(fig, use_container_width=True)

# --------------------------------------------------
# DATE-BASED RISK ANALYSIS
# --------------------------------------------------

def date_risk_analysis(df):
    result = df.copy()

    delivery_col = find_column(result, [
        "delivery_date", "expected_delivery_date",
        "planned_delivery_date", "promised_delivery_date",
        "schedule_delivery_date", "due_date"
    ])

    required_col = find_column(result, [
        "required_date", "material_required_date",
        "need_by_date", "production_required_date",
        "requirement_date"
    ])

    actual_col = find_column(result, [
        "actual_delivery_date", "received_date",
        "actual_receipt_date"
    ])

    status_col = find_column(result, [
        "status", "po_status", "delivery_status"
    ])

    if not delivery_col:
        st.warning(
            "No recognised delivery-date column was found. "
            "Include a delivery_date or expected_delivery_date column."
        )
        return None

    result["_delivery"] = parse_dates(result[delivery_col])
    result["_required"] = (
        parse_dates(result[required_col]) if required_col else pd.NaT
    )
    result["_actual"] = (
        parse_dates(result[actual_col]) if actual_col else pd.NaT
    )

    today = pd.Timestamp(date.today())

    def classify(row):
        delivery = row["_delivery"]
        required = row["_required"]
        actual = row["_actual"]

        if pd.isna(delivery):
            return "UNKNOWN", "Delivery date missing"

        if not pd.isna(actual):
            if not pd.isna(required) and actual > required:
                return "HIGH", "Delivered after required date"
            if actual > delivery:
                return "MEDIUM", "Delivered later than planned"
            return "LOW", "Delivery completed"

        if not pd.isna(required) and delivery > required:
            return "HIGH", "Expected after material required date"

        days = (delivery.normalize() - today).days

        if days < 0:
            return "HIGH", "Delivery overdue"

        if days <= 3:
            return "MEDIUM", "Delivery due within 3 days"

        if days <= 7:
            return "MEDIUM", "Delivery due within 7 days"

        return "LOW", "Delivery date within schedule"

    classifications = result.apply(classify, axis=1)
    result["Risk Level"] = [x[0] for x in classifications]
    result["Risk Reason"] = [x[1] for x in classifications]

    result["Days Until Delivery"] = (
        result["_delivery"].dt.normalize() - today
    ).dt.days

    if status_col:
        status = result[status_col].astype(str).str.lower()
        completed = status.str.contains(
            "received|delivered|completed|closed",
            regex=True
        )
        result.loc[completed, "Risk Level"] = result.loc[
            completed, "Risk Level"
        ].replace({"HIGH": "HIGH", "MEDIUM": "MEDIUM", "LOW": "LOW"})
    return result

def show_date_risks(df):
    st.subheader("Delivery and Schedule Risk Analysis")

    analysed = date_risk_analysis(df)
    if analysed is None:
        return

    counts = analysed["Risk Level"].value_counts()
    high = int(counts.get("HIGH", 0))
    medium = int(counts.get("MEDIUM", 0))
    low = int(counts.get("LOW", 0))
    unknown = int(counts.get("UNKNOWN", 0))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("High risk", high)
    c2.metric("Medium risk", medium)
    c3.metric("Low risk", low)
    c4.metric("Unknown dates", unknown)

    fig = go.Figure(data=[go.Pie(
        labels=["High", "Medium", "Low", "Unknown"],
        values=[high, medium, low, unknown],
        marker=dict(colors=[RED, AMBER, GREEN, GREY]),
        hole=0.48
    )])
    fig.update_layout(title="Delivery Risk Distribution")
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("#### Delivery risk details")
    display_cols = [
        c for c in analysed.columns
        if not c.startswith("_")
    ]
    st.dataframe(
        analysed[display_cols].style.map(
            lambda value: (
                f"background-color: {risk_colour(str(value))}; "
                "color: white; font-weight: bold"
            ) if str(value) in ["HIGH", "LOW", "UNKNOWN"]
            else (
                f"background-color: {AMBER}; color: #222; "
                "font-weight: bold"
            ) if str(value) == "MEDIUM" else "",
            subset=["Risk Level"]
        ),
        use_container_width=True
    )

    high_rows = analysed[analysed["Risk Level"] == "HIGH"]
    if not high_rows.empty:
        st.error(f"{len(high_rows)} records require immediate attention.")
        st.dataframe(high_rows[display_cols], use_container_width=True)

    return analysed

# --------------------------------------------------
# BASIC MATERIAL SHORTAGE ANALYSIS
# --------------------------------------------------

def show_mrp_analysis(df):
    st.subheader("Material Planning and MRP")

    required = find_column(df, [
        "required_qty", "required_quantity", "demand_qty",
        "requirement_qty", "total_required_qty"
    ])
    stock = find_column(df, [
        "available_stock", "available_qty", "stock_qty",
        "inventory_qty", "on_hand_qty"
    ])
    reserved = find_column(df, [
        "reserved_stock", "reserved_qty", "allocated_qty"
    ])
    po = find_column(df, [
        "open_po_qty", "open_purchase_order_qty",
        "po_quantity", "open_order_qty"
    ])

    if not required or not stock:
        st.warning(
            "Could not identify required quantity and available stock. "
            "Please check the column names in your MRP file."
        )
        st.dataframe(df.head(100), use_container_width=True)
        return

    data = df.copy()
    data["_required"] = pd.to_numeric(data[required], errors="coerce").fillna(0)
    data["_stock"] = pd.to_numeric(data[stock], errors="coerce").fillna(0)
    data["_reserved"] = (
        pd.to_numeric(data[reserved], errors="coerce").fillna(0)
        if reserved else 0
    )
    data["_po"] = (
        pd.to_numeric(data[po], errors="coerce").fillna(0)
        if po else 0
    )

    data["Net Stock"] = data["_stock"] - data["_reserved"]
    data["Total Supply"] = data["Net Stock"] + data["_po"]
    data["Shortage Quantity"] = (
        data["_required"] - data["Total Supply"]
    ).clip(lower=0)

    data["Coverage %"] = (
        data["Total Supply"] / data["_required"].replace(0, float("nan"))
    ) * 100

    data["Material Risk"] = "UNKNOWN"
    valid = data["_required"] > 0
    data.loc[valid, "Material Risk"] = "LOW"
    data.loc[valid & (data["Coverage %"] < 100), "Material Risk"] = "MEDIUM"
    data.loc[valid & (data["Coverage %"] < 80), "Material Risk"] = "HIGH"

    high = int((data["Material Risk"] == "HIGH").sum())
    medium = int((data["Material Risk"] == "MEDIUM").sum())
    low = int((data["Material Risk"] == "LOW").sum())

    a, b, c = st.columns(3)
    a.metric("High material risk", high)
    b.metric("Medium material risk", medium)
    c.metric("Low material risk", low)

    st.dataframe(data.drop(
        columns=["_required", "_stock", "_reserved", "_po"]
    ), use_container_width=True)

    chart = data["Material Risk"].value_counts().rename_axis(
        "Risk"
    ).reset_index(name="Records")
    fig = px.bar(
        chart, x="Risk", y="Records", color="Risk",
        color_discrete_map={
            "HIGH": RED, "MEDIUM": AMBER,
            "LOW": GREEN, "UNKNOWN": GREY
        },
        title="Material Risk Distribution"
    )
    st.plotly_chart(fig, use_container_width=True)

# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "plm_frames" not in st.session_state:
    st.session_state.plm_frames = []
if "erp_frames" not in st.session_state:
    st.session_state.erp_frames = []

# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

st.sidebar.title("PLM–ERP Intelligence")
st.sidebar.caption("Manufacturing Decision Support")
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

st.title("PLM–ERP Intelligence Dashboard")
st.caption("Integrated material planning, engineering change and procurement risk analysis")
st.markdown("**Developed by TEJESHWNI KALEKAR**")

# --------------------------------------------------
# UPLOAD PAGE
# --------------------------------------------------

if page == "PLM & ERP File Upload":
    st.header("PLM and ERP Data Upload")

    tab1, tab2, tab3 = st.tabs([
        "PLM Upload", "ERP Upload", "Combined Analysis"
    ])

    with tab1:
        plm_files = st.file_uploader(
            "Upload PLM CSV or Excel files",
            type=["csv", "xlsx", "xls"],
            accept_multiple_files=True,
            key="plm_upload"
        )
        if plm_files:
            st.session_state.plm_frames = load_multiple(plm_files)
        display_file_analysis(
            st.session_state.plm_frames, "PLM File Analysis"
        )

    with tab2:
        erp_files = st.file_uploader(
            "Upload ERP CSV or Excel files",
            type=["csv", "xlsx", "xls"],
            accept_multiple_files=True,
            key="erp_upload"
        )
        if erp_files:
            st.session_state.erp_frames = load_multiple(erp_files)
        display_file_analysis(
            st.session_state.erp_frames, "ERP File Analysis"
        )

    with tab3:
        st.subheader("Preliminary PLM–ERP Component Matching")
        if not st.session_state.plm_frames or not st.session_state.erp_frames:
            st.info("Upload at least one PLM file and one ERP file.")
        else:
            def extract_ids(frames):
                ids = set()
                for _, df in frames:
                    col = find_column(df, [
                        "component_id", "part_number",
                        "part_id", "item_code", "item_id",
                        "material_id", "material_code"
                    ])
                    if col:
                        ids.update(
                            df[col].dropna().astype(str).str.strip()
                        )
                return ids

            plm_ids = extract_ids(st.session_state.plm_frames)
            erp_ids = extract_ids(st.session_state.erp_frames)
            matched = plm_ids & erp_ids
            unmatched_plm = plm_ids - erp_ids
            unmatched_erp = erp_ids - plm_ids

            match_rate = (
                len(matched) / len(plm_ids) * 100
                if plm_ids else 0
            )

            a, b, c = st.columns(3)
            a.metric("PLM component IDs", len(plm_ids))
            b.metric("ERP component IDs", len(erp_ids))
            c.metric("Exact ID match rate", f"{match_rate:.1f}%")

            st.write(f"Matched IDs: {len(matched)}")
            st.write(f"Unmatched PLM IDs: {len(unmatched_plm)}")
            st.write(f"Unmatched ERP IDs: {len(unmatched_erp)}")

            st.caption(
                "This is preliminary exact-ID matching. It does not yet "
                "perform complete BOM revision, inventory, purchase-order "
                "or engineering-change impact calculations."
            )

    if st.button("Clear uploaded files"):
        st.session_state.plm_frames = []
        st.session_state.erp_frames = []
        st.rerun()

# --------------------------------------------------
# MATERIAL PLANNING
# --------------------------------------------------

elif page == "Material Planning & MRP":
    st.header("Material Planning and MRP")
    mrp_file = st.file_uploader(
        "Upload MRP data",
        type=["csv", "xlsx", "xls"],
        key="mrp_file"
    )
    if mrp_file:
        df = read_upload(mrp_file)
        if df is not None:
            show_mrp_analysis(df)
            st.divider()
            show_date_risks(df)

# --------------------------------------------------
# ENGINEERING CHANGE
# --------------------------------------------------

elif page == "Engineering Change Impact":
    st.header("Engineering Change Impact")
    eco_file = st.file_uploader(
        "Upload engineering change / BOM data",
        type=["csv", "xlsx", "xls"],
        key="eco_file"
    )
    if eco_file:
        df = read_upload(eco_file)
        if df is not None:
            st.metric("Records", len(df))
            st.dataframe(df, use_container_width=True)
            date_col = find_column(df, [
                "effective_date", "change_date",
                "implementation_date", "eco_date"
            ])
            if date_col:
                st.subheader("Engineering Change Date Review")
                dates = parse_dates(df[date_col])
                today = pd.Timestamp(date.today())
                review = df.copy()
                review["Date Risk"] = "UNKNOWN"
                review.loc[dates.notna(), "Date Risk"] = "LOW"
                review.loc[
                    dates.notna() & (dates <= today + pd.Timedelta(days=7)),
                    "Date Risk"
                ] = "MEDIUM"
                review.loc[
                    dates.notna() & (dates < today),
                    "Date Risk"
                ] = "HIGH"
                st.dataframe(review, use_container_width=True)

# --------------------------------------------------
# PROCUREMENT
# --------------------------------------------------

elif page == "Procurement Recommendations":
    st.header("Procurement Recommendations")
    po_file = st.file_uploader(
        "Upload purchase order data",
        type=["csv", "xlsx", "xls"],
        key="po_file"
    )
    if po_file:
        df = read_upload(po_file)
        if df is not None:
            show_date_risks(df)

# --------------------------------------------------
# SUPPLIER PERFORMANCE
# --------------------------------------------------

elif page == "Supplier Performance":
    st.header("Supplier Performance")
    supplier_file = st.file_uploader(
        "Upload supplier performance data",
        type=["csv", "xlsx", "xls"],
        key="supplier_file"
    )
    if supplier_file:
        df = read_upload(supplier_file)
        if df is not None:
            st.dataframe(df, use_container_width=True)
            delay_col = find_column(df, [
                "delay_days", "delivery_delay_days",
                "average_delay", "late_days"
            ])
            if delay_col:
                data = df.copy()
                data[delay_col] = pd.to_numeric(
                    data[delay_col], errors="coerce"
                )
                data["Supplier Risk"] = "LOW"
                data.loc[data[delay_col] > 0, "Supplier Risk"] = "MEDIUM"
                data.loc[data[delay_col] > 7, "Supplier Risk"] = "HIGH"
                st.dataframe(data, use_container_width=True)

# --------------------------------------------------
# EXECUTIVE DASHBOARD
# --------------------------------------------------

elif page == "Executive Dashboard":
    st.header("Executive Dashboard")
    st.info(
        "Upload your PLM, ERP, MRP and purchase-order files in the "
        "PLM & ERP File Upload and relevant analysis sections."
    )

    all_frames = (
        st.session_state.plm_frames + st.session_state.erp_frames
    )
    st.metric("Uploaded PLM and ERP files", len(all_frames))

    if all_frames:
        st.subheader("Uploaded data overview")
        overview = pd.DataFrame([
            {
                "File": name,
                "Rows": len(df),
                "Columns": len(df.columns),
                "Missing cells": int(df.isna().sum().sum())
            }
            for name, df in all_frames
        ])
        st.dataframe(overview, use_container_width=True)

    st.subheader("Risk colour legend")
    x, y, z, w = st.columns(4)
    x.markdown(f'<div class="risk-high">HIGH RISK</div>', unsafe_allow_html=True)
    y.markdown(f'<div class="risk-medium">MEDIUM RISK</div>', unsafe_allow_html=True)
    z.markdown(f'<div class="risk-low">LOW RISK</div>', unsafe_allow_html=True)
    w.markdown(f'<div class="risk-unknown">UNKNOWN</div>', unsafe_allow_html=True)

# --------------------------------------------------
# DATA EXPLORER
# --------------------------------------------------

elif page == "Technical Data Explorer":
    st.header("Technical Data Explorer")
    data_file = st.file_uploader(
        "Upload a data file to explore",
        type=["csv", "xlsx", "xls"],
        key="explorer_file"
    )
    if data_file:
        df = read_upload(data_file)
        if df is not None:
            st.write("Data shape:", df.shape)
            st.write("Column names:", list(df.columns))
            st.dataframe(df, use_container_width=True)
            st.write("Statistical summary")
            st.dataframe(df.describe(include="all").T, use_container_width=True)

# --------------------------------------------------
# ABOUT
# --------------------------------------------------

elif page == "About Project":
    st.header("About the Project")
    st.write("""
    **PLM–ERP Intelligence Dashboard**

    This dashboard is designed to support manufacturing decision-making
    by bringing together product lifecycle information and enterprise
    resource planning data.

    Key areas include:
    - PLM and ERP file inspection
    - Preliminary component ID matching
    - Material planning and shortage analysis
    - Engineering change date review
    - Purchase order delivery-date risk analysis
    - Supplier delivery performance review

    Automated live API connectivity and synchronisation with enterprise
    PLM and ERP platforms are future development stages.
    """)
    st.markdown("**Developed by TEJESHWINI KALEKAR**")
