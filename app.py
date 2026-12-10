
import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import hashlib
import json
import io
import os
import re
from datetime import date, datetime, timedelta

# ============================================================
# PLM–ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWINI KALEKAR
# ============================================================

st.set_page_config(
    page_title="PLM–ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide"
)

# ============================================================
# THEME
# ============================================================

RED = "#B71C1C"
AMBER = "#F9A825"
GREEN = "#1B5E20"
BLUE = "#1565C0"
GREY = "#546E7A"
DARK = "#263238"

DB_PATH = os.environ.get("DB_PATH", "plm_erp_reports.db")

st.markdown("""
<style>
    .stApp {
        background-color: #F5F7FA;
    }

    h1, h2, h3 {
        color: #263238;
    }

    div[data-testid="stMetric"] {
        background: white;
        border: 1px solid #D9E0E7;
        padding: 15px;
        border-radius: 10px;
        box-shadow: 0 2px 5px rgba(0,0,0,0.05);
    }

    div[data-testid="stMetricLabel"] {
        color: #455A64;
        font-weight: 600;
    }

    div[data-testid="stMetricValue"] {
        color: #263238;
        font-weight: 700;
    }

    .main-header {
        background: #263238;
        padding: 22px;
        border-radius: 12px;
        color: white;
        margin-bottom: 18px;
    }

    .main-header h1 {
        color: white;
        margin-bottom: 5px;
    }

    .main-header p {
        color: #ECEFF1;
        margin: 0;
    }

    .section-header {
        background: white;
        border-left: 6px solid #1565C0;
        padding: 12px 16px;
        border-radius: 6px;
        margin-top: 15px;
        margin-bottom: 12px;
    }

    .footer {
        text-align: center;
        color: #607D8B;
        padding: 20px;
        font-size: 13px;
    }

    .risk-high {
        color: #B71C1C;
        font-weight: bold;
    }

    .risk-medium {
        color: #E65100;
        font-weight: bold;
    }

    .risk-low {
        color: #1B5E20;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)


# ============================================================
# DATABASE
# ============================================================

def get_connection():
    connection = sqlite3.connect(DB_PATH, check_same_thread=False)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id TEXT PRIMARY KEY,
            created_at TEXT,
            plm_filename TEXT,
            erp_filename TEXT,
            fingerprint TEXT UNIQUE,
            metrics_json TEXT,
            tables_json TEXT,
            plm_file BLOB,
            erp_file BLOB
        )
    """)

    connection.commit()
    return connection


def save_report(
    report_id,
    plm_filename,
    erp_filename,
    fingerprint,
    metrics,
    tables,
    plm_bytes,
    erp_bytes
):
    connection = get_connection()

    serial_tables = {
        name: frame.to_json(orient="split", date_format="iso")
        for name, frame in tables.items()
    }

    connection.execute("""
        INSERT OR IGNORE INTO reports (
            report_id,
            created_at,
            plm_filename,
            erp_filename,
            fingerprint,
            metrics_json,
            tables_json,
            plm_file,
            erp_file
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        report_id,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        plm_filename,
        erp_filename,
        fingerprint,
        json.dumps(metrics, default=str),
        json.dumps(serial_tables),
        plm_bytes,
        erp_bytes
    ))

    connection.commit()
    connection.close()


def get_reports():
    connection = get_connection()

    frame = pd.read_sql_query("""
        SELECT report_id, created_at, plm_filename, erp_filename
        FROM reports
        ORDER BY created_at DESC
    """, connection)

    connection.close()
    return frame


def load_report(report_id):
    connection = get_connection()

    cursor = connection.execute("""
        SELECT metrics_json, tables_json, plm_filename, erp_filename
        FROM reports
        WHERE report_id = ?
    """, (report_id,))

    result = cursor.fetchone()
    connection.close()

    if not result:
        return None

    metrics = json.loads(result[0])
    raw_tables = json.loads(result[1])

    tables = {
        name: pd.read_json(io.StringIO(value), orient="split")
        for name, value in raw_tables.items()
    }

    return {
        "metrics": metrics,
        "tables": tables,
        "plm_filename": result[2],
        "erp_filename": result[3]
    }


def delete_report(report_id):
    connection = get_connection()
    connection.execute(
        "DELETE FROM reports WHERE report_id = ?",
        (report_id,)
    )
    connection.commit()
    connection.close()


# ============================================================
# COLUMN NORMALIZATION AND DETECTION
# ============================================================

def norm(value):
    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower().strip()
    )


ALIASES = {
    "component_id": [
        "component_id", "componentid", "part_id",
        "partid", "item_code", "itemcode",
        "material_code", "materialcode",
        "item_id", "itemid"
    ],

    "component_name": [
        "component_name", "componentname",
        "part_name", "partname", "item_name",
        "itemname", "material_name", "description"
    ],

    "product_id": [
        "product_id", "productid",
        "product_code", "productcode",
        "assembly_id", "assemblyid"
    ],

    "quantity": [
        "quantity", "qty", "component_qty",
        "component_quantity", "bom_qty",
        "required_qty", "usage_quantity"
    ],

    "revision": [
        "revision", "revision_no",
        "revision_number", "rev", "version"
    ],

    "available_stock": [
        "available_stock", "available_qty",
        "available_quantity", "stock",
        "stock_qty", "on_hand",
        "on_hand_qty", "inventory_qty"
    ],

    "reserved_stock": [
        "reserved_stock", "reserved_qty",
        "reserved_quantity", "allocated_qty"
    ],

    "open_po": [
        "open_po", "open_po_qty",
        "open_purchase_order", "po_quantity",
        "ordered_qty", "open_order_qty"
    ],

    "required_qty": [
        "required_qty", "required_quantity",
        "demand_qty", "demand_quantity",
        "planned_qty", "mrp_required_qty"
    ],

    "expected_date": [
        "expected_date", "expected_delivery_date",
        "promised_date", "planned_delivery_date"
    ],

    "required_date": [
        "required_date", "need_by_date",
        "required_delivery_date", "demand_date"
    ],

    "actual_date": [
        "actual_date", "actual_delivery_date",
        "received_date", "delivery_date"
    ],

    "supplier_id": [
        "supplier_id", "supplierid",
        "vendor_id", "vendorid", "supplier_code"
    ],

    "supplier_name": [
        "supplier_name", "suppliername",
        "vendor_name", "vendorname"
    ],

    "old_quantity": [
        "old_quantity", "old_qty",
        "previous_qty", "previous_quantity"
    ],

    "new_quantity": [
        "new_quantity", "new_qty",
        "revised_qty", "revised_quantity"
    ],

    "production_qty": [
        "production_qty", "production_quantity",
        "order_qty", "batch_qty"
    ],

    "eco_id": [
        "eco_id", "ecoid", "change_id",
        "engineering_change_id"
    ],

    "eco_status": [
        "eco_status", "change_status",
        "approval_status", "status"
    ],

    "production_order": [
        "production_order", "production_order_id",
        "work_order", "work_order_id"
    ],

    "start_date": [
        "start_date", "planned_start_date",
        "production_start_date"
    ],

    "end_date": [
        "end_date", "due_date",
        "planned_end_date", "completion_date"
    ],

    "status": [
        "status", "order_status",
        "production_status"
    ]
}


def find_col(frame, aliases):
    if frame is None or frame.empty:
        return None

    lookup = {norm(col): col for col in frame.columns}

    for alias in aliases:
        key = norm(alias)
        if key in lookup:
            return lookup[key]

    return None


def find_standard_col(frame, standard_name):
    return find_col(frame, ALIASES.get(standard_name, [standard_name]))


def get_series(frame, standard_name, default=None):
    col = find_standard_col(frame, standard_name)

    if col is None:
        return pd.Series(default, index=frame.index)

    return frame[col]


def numeric(series, default=0):
    return pd.to_numeric(series, errors="coerce").fillna(default)


def date_series(series):
    return pd.to_datetime(series, errors="coerce", dayfirst=True)


def canonical(frame, standard_name, default=None):
    result = frame.copy()
    col = find_standard_col(result, standard_name)

    if col is not None:
        result[standard_name] = result[col]
    elif default is not None:
        result[standard_name] = default

    return result


# ============================================================
# WORKBOOK READING
# ============================================================

def read_workbook(uploaded_file):
    filename = uploaded_file.name.lower()
    content = uploaded_file.getvalue()

    if filename.endswith(".csv"):
        return {"Data": pd.read_csv(io.BytesIO(content))}

    if filename.endswith((".xlsx", ".xls")):
        return pd.read_excel(
            io.BytesIO(content),
            sheet_name=None
        )

    raise ValueError("Please upload an Excel or CSV file.")


def choose_sheet(workbook, keywords):
    if not workbook:
        return pd.DataFrame()

    normalized = {
        norm(name): name for name in workbook.keys()
    }

    for keyword in keywords:
        key = norm(keyword)

        for sheet_key, original_name in normalized.items():
            if key in sheet_key:
                return workbook[original_name].copy()

    return pd.DataFrame()


def sheet_summary(workbook, label):
    st.markdown(f"**{label} workbook sheets**")

    for sheet_name, frame in workbook.items():
        st.write(
            f"- {sheet_name}: {len(frame):,} rows, "
            f"{len(frame.columns)} columns"
        )


# ============================================================
# GENERAL DISPLAY HELPERS
# ============================================================

def metric(items):
    """Display metrics in responsive columns."""

    if not items:
        return

    columns = st.columns(len(items))

    for column, (label, value) in zip(columns, items):
        column.metric(label, value)


def show_table(frame, height=350):
    if frame is None or frame.empty:
        st.info("No records available for this analysis.")
        return

    st.dataframe(
        frame,
        use_container_width=True,
        height=height,
        hide_index=True
    )


def colour_table(frame):
    if frame is None or frame.empty:
        return frame

    def colour_value(value):
        text_value = str(value).lower()

        if "high" in text_value or "shortage" in text_value:
            return "background-color: #FFCDD2; color: #B71C1C"

        if "medium" in text_value:
            return "background-color: #FFF3CD; color: #8D5700"

        if "low" in text_value or "covered" in text_value:
            return "background-color: #C8E6C9; color: #1B5E20"

        return ""

    return frame.style.map(colour_value)


def risk_counts(frame, columns):
    if frame is None or frame.empty:
        return {"High": 0, "Medium": 0, "Low": 0}

    selected = None

    for col in columns:
        if col in frame.columns:
            selected = col
            break

    if selected is None:
        return {"High": 0, "Medium": 0, "Low": 0}

    values = frame[selected].astype(str).str.lower()

    return {
        "High": int(values.str.contains("high|shortage", regex=True).sum()),
        "Medium": int(values.str.contains("medium", regex=True).sum()),
        "Low": int(values.str.contains("low|covered", regex=True).sum())
    }


def risk_chart(frame, column, title):
    if frame is None or frame.empty or column not in frame.columns:
        st.info("No risk data available.")
        return

    counts = (
        frame[column]
        .fillna("Unknown")
        .astype(str)
        .value_counts()
        .rename_axis("Risk")
        .reset_index(name="Records")
    )

    fig = px.bar(
        counts,
        x="Risk",
        y="Records",
        color="Risk",
        color_discrete_map={
            "High": RED,
            "Medium": AMBER,
            "Low": GREEN,
            "Unknown": GREY
        },
        title=title,
        text="Records"
    )

    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        showlegend=False
    )

    st.plotly_chart(fig, use_container_width=True)


def download_excel(tables):
    output = io.BytesIO()

    with pd.ExcelWriter(
        output,
        engine="openpyxl"
    ) as writer:

        for name, frame in tables.items():
            if frame is None:
                continue

            safe_name = re.sub(r"[^A-Za-z0-9_]", "_", name)[:31]

            if not safe_name:
                safe_name = "Analysis"

            frame.to_excel(
                writer,
                sheet_name=safe_name,
                index=False
            )

    output.seek(0)
    return output.getvalue()


def download_csv(frame, filename):
    if frame is None:
        return

    st.download_button(
        "Download CSV",
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name=filename,
        mime="text/csv"
    )


# ============================================================
# PLM–ERP ANALYSIS
# ============================================================

def analyze_bom(ebom, mbom):
    if ebom.empty or mbom.empty:
        return pd.DataFrame()

    left = canonical(ebom, "component_id")
    right = canonical(mbom, "component_id")

    left = canonical(left, "product_id", "DEFAULT")
    right = canonical(right, "product_id", "DEFAULT")

    left = canonical(left, "quantity")
    right = canonical(right, "quantity")

    if "component_id" not in left.columns or "component_id" not in right.columns:
        return pd.DataFrame()

    if "quantity" not in left.columns or "quantity" not in right.columns:
        return pd.DataFrame()

    left["quantity"] = numeric(left["quantity"])
    right["quantity"] = numeric(right["quantity"])

    left = left[["component_id", "product_id", "quantity"]]
    right = right[["component_id", "product_id", "quantity"]]

    left = left.groupby(
        ["component_id", "product_id"],
        as_index=False
    )["quantity"].sum()

    right = right.groupby(
        ["component_id", "product_id"],
        as_index=False
    )["quantity"].sum()

    result = pd.merge(
        left,
        right,
        on=["component_id", "product_id"],
        how="outer",
        suffixes=("_PLM", "_ERP"),
        indicator=True
    )

    result["quantity_PLM"] = numeric(result["quantity_PLM"])
    result["quantity_ERP"] = numeric(result["quantity_ERP"])

    result["Quantity_Difference"] = (
        result["quantity_ERP"] - result["quantity_PLM"]
    )

    result["Match_Status"] = result.apply(
        lambda row:
            "Missing in ERP" if row["_merge"] == "left_only"
            else "Missing in PLM" if row["_merge"] == "right_only"
            else "Matched" if row["Quantity_Difference"] == 0
            else "Mismatch",
        axis=1
    )

    return result.drop(columns=["_merge"])


def analyze_inventory(inventory):
    if inventory.empty:
        return pd.DataFrame()

    result = canonical(inventory, "component_id")
    result = canonical(result, "available_stock", 0)
    result = canonical(result, "reserved_stock", 0)

    result["Available_Stock"] = numeric(result["available_stock"])
    result["Reserved_Stock"] = numeric(result["reserved_stock"])

    result["Net_Available"] = (
        result["Available_Stock"] - result["Reserved_Stock"]
    )

    result["Stock_Risk"] = result["Net_Available"].apply(
        lambda value: "High" if value <= 0 else "Low"
    )

    return result


def analyze_mrp(mrp, inventory):
    if mrp.empty:
        return pd.DataFrame()

    result = canonical(mrp, "component_id")
    result = canonical(result, "required_qty", 0)

    result["Required_Quantity"] = numeric(result["required_qty"])

    if not inventory.empty:
        inv = analyze_inventory(inventory)

        if not inv.empty and "component_id" in inv.columns:
            inv_small = inv[
                ["component_id", "Net_Available"]
            ].copy()

            inv_small = inv_small.groupby(
                "component_id",
                as_index=False
            )["Net_Available"].sum()

            result = result.merge(
                inv_small,
                on="component_id",
                how="left"
            )
        else:
            result["Net_Available"] = 0
    else:
        result["Net_Available"] = 0

    result["Net_Available"] = numeric(result["Net_Available"])

    result = canonical(result, "open_po", 0)
    result["Open_PO_Quantity"] = numeric(result["open_po"])

    result["Total_Supply"] = (
        result["Net_Available"] + result["Open_PO_Quantity"]
    )

    result["Shortage_Quantity"] = (
        result["Required_Quantity"] - result["Total_Supply"]
    ).clip(lower=0)

    result["Coverage_Percent"] = result.apply(
        lambda row:
            round(
                row["Total_Supply"] / row["Required_Quantity"] * 100,
                2
            )
            if row["Required_Quantity"] > 0
            else 100,
        axis=1
    )

    result["MRP_Risk"] = result["Shortage_Quantity"].apply(
        lambda value: "High" if value > 0 else "Low"
    )

    result = canonical(result, "required_date")

    if "required_date" in result.columns:
        result["Required_Date"] = date_series(result["required_date"])

    return result


def analyze_purchase_orders(purchase_orders):
    if purchase_orders.empty:
        return pd.DataFrame()

    result = canonical(purchase_orders, "component_id")
    result = canonical(result, "supplier_id")
    result = canonical(result, "expected_date")
    result = canonical(result, "required_date")
    result = canonical(result, "actual_date")

    result["Expected_Date"] = date_series(
        get_series(result, "expected_date")
    )

    result["Required_Date"] = date_series(
        get_series(result, "required_date")
    )

    result["Actual_Date"] = date_series(
        get_series(result, "actual_date")
    )

    today = pd.Timestamp(date.today())

    def classify(row):
        expected = row["Expected_Date"]
        required = row["Required_Date"]
        actual = row["Actual_Date"]

        if pd.notna(actual) and pd.notna(required):
            return "High" if actual > required else "Low"

        if pd.notna(expected) and pd.notna(required):
            return "High" if expected > required else "Low"

        if pd.notna(expected):
            if expected < today:
                return "High"

            if expected <= today + pd.Timedelta(days=3):
                return "Medium"

            return "Low"

        return "Unknown"

    result["Delivery_Risk"] = result.apply(classify, axis=1)

    result["Delay_Days"] = (
        result["Actual_Date"] - result["Expected_Date"]
    ).dt.days

    return result


def analyze_eco(eco):
    if eco.empty:
        return pd.DataFrame()

    result = canonical(eco, "component_id")
    result = canonical(result, "old_quantity", 0)
    result = canonical(result, "new_quantity", 0)
    result = canonical(result, "production_qty", 1)

    result["Old_Quantity"] = numeric(result["old_quantity"])
    result["New_Quantity"] = numeric(result["new_quantity"])
    result["Production_Quantity"] = numeric(result["production_qty"])

    result["Quantity_Change"] = (
        result["New_Quantity"] - result["Old_Quantity"]
    )

    result["Additional_Material"] = (
        result["Quantity_Change"].clip(lower=0)
        * result["Production_Quantity"]
    )

    result["Change_Risk"] = result["Additional_Material"].apply(
        lambda value: "High" if value > 0 else "Low"
    )

    result = canonical(result, "eco_id")
    result = canonical(result, "eco_status")

    return result


def analyze_suppliers(supplier_data):
    if supplier_data.empty:
        return pd.DataFrame()

    result = canonical(supplier_data, "supplier_id")
    result = canonical(result, "supplier_name")
    result = canonical(result, "expected_date")
    result = canonical(result, "actual_date")

    result["Expected_Date"] = date_series(
        get_series(result, "expected_date")
    )

    result["Actual_Date"] = date_series(
        get_series(result, "actual_date")
    )

    result["Delay_Days"] = (
        result["Actual_Date"] - result["Expected_Date"]
    ).dt.days

    result["Delay_Days"] = result["Delay_Days"].fillna(0)

    result["Supplier_Risk"] = result["Delay_Days"].apply(
        lambda value:
            "High" if value > 0
            else "Low"
    )

    return result


def analyze_production(production):
    if production.empty:
        return pd.DataFrame()

    result = canonical(production, "production_order")
    result = canonical(result, "start_date")
    result = canonical(result, "end_date")
    result = canonical(result, "status")

    result["Start_Date"] = date_series(
        get_series(result, "start_date")
    )

    result["End_Date"] = date_series(
        get_series(result, "end_date")
    )

    result["Order_Status"] = (
        get_series(result, "status", "Unknown")
        .fillna("Unknown")
        .astype(str)
    )

    today = pd.Timestamp(date.today())

    def schedule_risk(row):
        status = str(row["Order_Status"]).lower()

        if status in ["completed", "closed", "finished"]:
            return "Low"

        end_date = row["End_Date"]

        if pd.isna(end_date):
            return "Unknown"

        if end_date < today:
            return "High"

        if end_date <= today + pd.Timedelta(days=3):
            return "Medium"

        return "Low"

    result["Schedule_Risk"] = result.apply(
        schedule_risk,
        axis=1
    )

    return result


# ============================================================
# DASHBOARD CHARTS
# ============================================================

def chart_bom(frame):
    st.markdown("### 1. BOM Matching Analysis")

    if frame.empty:
        st.info("Upload PLM EBOM and ERP MBOM data to view BOM matching.")
        return

    counts = frame["Match_Status"].value_counts().reset_index()
    counts.columns = ["Match_Status", "Records"]

    fig = px.pie(
        counts,
        names="Match_Status",
        values="Records",
        title="PLM EBOM vs ERP MBOM",
        color="Match_Status",
        color_discrete_map={
            "Matched": GREEN,
            "Mismatch": RED,
            "Missing in ERP": AMBER,
            "Missing in PLM": BLUE
        },
        hole=0.4
    )

    st.plotly_chart(fig, use_container_width=True)
    show_table(frame)


def chart_inventory(frame):
    st.markdown("### 2. Inventory Analysis")

    if frame.empty:
        st.info("Inventory data is not available.")
        return

    metric([
        ("Total Components", len(frame)),
        ("High Stock Risk", int((frame["Stock_Risk"] == "High").sum())),
        ("Low Stock Risk", int((frame["Stock_Risk"] == "Low").sum()))
    ])

    if "component_id" in frame.columns:
        fig = px.bar(
            frame,
            x="component_id",
            y="Net_Available",
            color="Stock_Risk",
            title="Net Available Inventory",
            color_discrete_map={
                "High": RED,
                "Low": GREEN
            }
        )

        st.plotly_chart(fig, use_container_width=True)

    show_table(frame)


def chart_mrp(frame):
    st.markdown("### 3. Material Requirements Planning")

    if frame.empty:
        st.info("MRP data is not available.")
        return

    high = int((frame["MRP_Risk"] == "High").sum())
    low = int((frame["MRP_Risk"] == "Low").sum())

    metric([
        ("MRP Records", len(frame)),
        ("Shortage Items", high),
        ("Covered Items", low)
    ])

    if "component_id" in frame.columns:
        fig = px.bar(
            frame,
            x="component_id",
            y="Shortage_Quantity",
            color="MRP_Risk",
            title="Material Shortage by Component",
            color_discrete_map={
                "High": RED,
                "Low": GREEN
            }
        )

        st.plotly_chart(fig, use_container_width=True)

    show_table(frame)


def chart_purchase_orders(frame):
    st.markdown("### 4. Purchase Order Delivery Risks")

    if frame.empty:
        st.info("Purchase order data is not available.")
        return

    metric([
        ("Purchase Orders", len(frame)),
        ("High Risk", int((frame["Delivery_Risk"] == "High").sum())),
        ("Medium Risk", int((frame["Delivery_Risk"] == "Medium").sum())),
        ("Low Risk", int((frame["Delivery_Risk"] == "Low").sum()))
    ])

    risk_chart(
        frame,
        "Delivery_Risk",
        "Purchase Order Delivery Risk"
    )

    show_table(frame)


def chart_eco(frame):
    st.markdown("### 5. Engineering Change Impact")

    if frame.empty:
        st.info("Engineering change data is not available.")
        return

    metric([
        ("Engineering Changes", len(frame)),
        ("High Impact Changes", int((frame["Change_Risk"] == "High").sum())),
        ("Additional Material", round(frame["Additional_Material"].sum(), 2))
    ])

    if "component_id" in frame.columns:
        fig = px.bar(
            frame,
            x="component_id",
            y="Additional_Material",
            color="Change_Risk",
            title="Additional Material Requirement Due to Engineering Changes",
            color_discrete_map={
                "High": RED,
                "Low": GREEN
            }
        )

        st.plotly_chart(fig, use_container_width=True)

    show_table(frame)


def chart_suppliers(frame):
    st.markdown("### 6. Supplier Performance")

    if frame.empty:
        st.info("Supplier performance data is not available.")
        return

    average_delay = round(frame["Delay_Days"].mean(), 2)

    metric([
        ("Supplier Records", len(frame)),
        ("Average Delay (Days)", average_delay),
        ("Delayed Records", int((frame["Delay_Days"] > 0).sum()))
    ])

    if "supplier_id" in frame.columns:
        grouped = frame.groupby(
            "supplier_id",
            as_index=False
        )["Delay_Days"].mean()

        fig = px.bar(
            grouped,
            x="supplier_id",
            y="Delay_Days",
            title="Average Supplier Delivery Delay",
            color="Delay_Days",
            color_continuous_scale=["#1B5E20", "#F9A825", "#B71C1C"]
        )

        st.plotly_chart(fig, use_container_width=True)

    show_table(frame)


def chart_production(frame):
    st.markdown("### 7. Production Schedule Monitoring")

    if frame.empty:
        st.info("Production order data is not available.")
        return

    metric([
        ("Production Orders", len(frame)),
        ("High Schedule Risk", int((frame["Schedule_Risk"] == "High").sum())),
        ("Medium Schedule Risk", int((frame["Schedule_Risk"] == "Medium").sum())),
        ("Low Schedule Risk", int((frame["Schedule_Risk"] == "Low").sum()))
    ])

    risk_chart(
        frame,
        "Schedule_Risk",
        "Production Schedule Risk"
    )

    show_table(frame)


# ============================================================
# SIDEBAR AND HEADER
# ============================================================

st.markdown("""
<div class="main-header">
    <h1>📊 PLM–ERP Intelligence Dashboard</h1>
    <p>Integrated Engineering, Material Planning and Manufacturing Risk Monitoring</p>
</div>
""", unsafe_allow_html=True)

st.markdown("**Developed by TEJESHWINI KALEKAR**")

st.sidebar.title("Dashboard Navigation")

page = st.sidebar.radio(
    "Select Dashboard Section",
    [
        "Executive Dashboard",
        "BOM Matching",
        "Inventory and MRP",
        "Purchase Order Risks",
        "Engineering Change Impact",
        "Supplier Performance",
        "Production Schedule",
        "Saved Reports & History",
        "Data Explorer"
    ]
)

st.sidebar.divider()
st.sidebar.subheader("Upload Data")

plm_file = st.sidebar.file_uploader(
    "Upload PLM Workbook",
    type=["xlsx", "xls", "csv"],
    key="plm_upload"
)

erp_file = st.sidebar.file_uploader(
    "Upload ERP Workbook",
    type=["xlsx", "xls", "csv"],
    key="erp_upload"
)

st.sidebar.caption(
    "Upload one PLM workbook and one ERP workbook. "
    "The required analysis sheets should be included in the workbooks."
)


# ============================================================
# SAVED REPORTS AND HISTORY
# ============================================================

if page == "Saved Reports & History":

    st.title("📁 Saved Reports & History")

    reports = get_reports()

    if reports.empty:
        st.info(
            "No saved reports are available yet. "
            "Upload PLM and ERP workbooks and run the dashboard first."
        )
    else:
        show_table(reports)

        report_ids = reports["report_id"].tolist()

        selected_id = st.selectbox(
            "Select a report",
            report_ids
        )

        report = load_report(selected_id)

        if report:
            st.subheader("Selected Report")

            st.write(
                f"PLM file: {report['plm_filename']}"
            )
            st.write(
                f"ERP file: {report['erp_filename']}"
            )

            metric([
                ("Report ID", selected_id),
                ("Analysis Tables", len(report["tables"]))
            ])

            st.subheader("Report Analysis")

            for name, frame in report["tables"].items():
                with st.expander(name):
                    show_table(frame)

            excel_bytes = download_excel(report["tables"])

            st.download_button(
                "Download Selected Report as Excel",
                data=excel_bytes,
                file_name=f"{selected_id}_analysis.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

            if st.button("Delete Selected Report", type="secondary"):
                delete_report(selected_id)
                st.success("Selected report deleted.")
                st.rerun()

        st.divider()
        st.subheader("Compare Two Reports")

        if len(report_ids) >= 2:
            col1, col2 = st.columns(2)

            with col1:
                first_id = st.selectbox(
                    "First report",
                    report_ids,
                    key="compare_first"
                )

            with col2:
                second_id = st.selectbox(
                    "Second report",
                    report_ids,
                    index=1,
                    key="compare_second"
                )

            if first_id != second_id:
                first = load_report(first_id)
                second = load_report(second_id)

                if first and second:
                    first_metrics = first["metrics"]
                    second_metrics = second["metrics"]

                    comparison = []

                    for key in sorted(
                        set(first_metrics) | set(second_metrics)
                    ):
                        comparison.append({
                            "Metric": key,
                            "First Report": first_metrics.get(key),
                            "Second Report": second_metrics.get(key)
                        })

                    show_table(pd.DataFrame(comparison))
        else:
            st.info("At least two saved reports are required for comparison.")

    st.stop()


# ============================================================
# REQUIRE BOTH WORKBOOKS
# ============================================================

if not plm_file or not erp_file:
    st.info(
        "Please upload one PLM workbook and one ERP workbook "
        "using the sidebar to begin the analysis."
    )

    st.subheader("Required Workbook Structure")

    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**PLM workbook**")
        st.write("- EBOM")
        st.write("- ECO / Engineering Change")

    with col2:
        st.markdown("**ERP workbook**")
        st.write("- MBOM")
        st.write("- Inventory")
        st.write("- MRP")
        st.write("- Purchase Orders")
        st.write("- Supplier Performance")
        st.write("- Production Orders")

    st.stop()


# ============================================================
# READ WORKBOOKS
# ============================================================

try:
    plm_bytes = plm_file.getvalue()
    erp_bytes = erp_file.getvalue()

    plm_workbook = read_workbook(plm_file)
    erp_workbook = read_workbook(erp_file)

except Exception as error:
    st.error(f"Unable to read uploaded workbook: {error}")
    st.stop()


# ============================================================
# SHEET DETECTION
# ============================================================

with st.expander("View Uploaded Workbook Details"):
    sheet_summary(plm_workbook, "PLM")
    sheet_summary(erp_workbook, "ERP")


ebom = choose_sheet(plm_workbook, ["EBOM", "EngineeringBOM"])
eco = choose_sheet(
    plm_workbook,
    ["ECO", "EngineeringChange", "ChangeOrder"]
)

mbom = choose_sheet(erp_workbook, ["MBOM", "ManufacturingBOM"])
inventory = choose_sheet(erp_workbook, ["Inventory", "Stock"])
mrp = choose_sheet(erp_workbook, ["MRP", "MaterialRequirement"])
purchase_orders = choose_sheet(
    erp_workbook,
    ["PurchaseOrders", "PurchaseOrder", "PO"]
)
suppliers = choose_sheet(
    erp_workbook,
    ["SupplierPerformance", "Supplier"]
)
production = choose_sheet(
    erp_workbook,
    ["ProductionOrders", "ProductionOrder", "WorkOrder"]
)


# ============================================================
# RUN ANALYSIS
# ============================================================

bom_result = analyze_bom(ebom, mbom)
inventory_result = analyze_inventory(inventory)
mrp_result = analyze_mrp(mrp, inventory)
po_result = analyze_purchase_orders(purchase_orders)
eco_result = analyze_eco(eco)
supplier_result = analyze_suppliers(suppliers)
production_result = analyze_production(production)


# ============================================================
# COMBINED TABLES
# ============================================================

tables = {
    "BOM_Matching": bom_result,
    "Inventory_Analysis": inventory_result,
    "MRP_Analysis": mrp_result,
    "Purchase_Order_Risks": po_result,
    "Engineering_Change_Impact": eco_result,
    "Supplier_Performance": supplier_result,
    "Production_Schedule": production_result
}


# ============================================================
# REPORT METRICS
# ============================================================

metrics = {
    "BOM Records": len(bom_result),
    "BOM Mismatches": (
        int((bom_result["Match_Status"] != "Matched").sum())
        if not bom_result.empty else 0
    ),
    "Inventory High Risk": (
        int((inventory_result["Stock_Risk"] == "High").sum())
        if not inventory_result.empty else 0
    ),
    "MRP Shortage Items": (
        int((mrp_result["MRP_Risk"] == "High").sum())
        if not mrp_result.empty else 0
    ),
    "High PO Risks": (
        int((po_result["Delivery_Risk"] == "High").sum())
        if not po_result.empty else 0
    ),
    "High ECO Impacts": (
        int((eco_result["Change_Risk"] == "High").sum())
        if not eco_result.empty else 0
    ),
    "Supplier Delays": (
        int((supplier_result["Delay_Days"] > 0).sum())
        if not supplier_result.empty else 0
    ),
    "High Production Risks": (
        int((production_result["Schedule_Risk"] == "High").sum())
        if not production_result.empty else 0
    )
}


# ============================================================
# SAVE REPORT
# ============================================================

fingerprint = hashlib.sha256(
    plm_bytes + erp_bytes
).hexdigest()

report_id = "RPT-" + fingerprint[:12].upper()

save_report(
    report_id=report_id,
    plm_filename=plm_file.name,
    erp_filename=erp_file.name,
    fingerprint=fingerprint,
    metrics=metrics,
    tables=tables,
    plm_bytes=plm_bytes,
    erp_bytes=erp_bytes
)


# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================

if page == "Executive Dashboard":

    st.title("Executive Dashboard")

    st.caption(
        f"Analysis generated: {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}"
    )

    st.success(f"Analysis report saved: {report_id}")

    st.markdown("### Overall Risk and Performance Indicators")

    metric([
        ("BOM Mismatches", metrics["BOM Mismatches"]),
        ("Inventory High Risk", metrics["Inventory High Risk"]),
        ("MRP Shortages", metrics["MRP Shortage Items"]),
        ("High PO Risks", metrics["High PO Risks"])
    ])

    metric([
        ("High ECO Impacts", metrics["High ECO Impacts"]),
        ("Supplier Delays", metrics["Supplier Delays"]),
        ("Production Risks", metrics["High Production Risks"]),
        ("Total BOM Records", metrics["BOM Records"])
    ])

    st.divider()

    chart_bom(bom_result)
    st.divider()

    chart_inventory(inventory_result)
    st.divider()

    chart_mrp(mrp_result)
    st.divider()

    chart_purchase_orders(po_result)
    st.divider()

    chart_eco(eco_result)
    st.divider()

    chart_suppliers(supplier_result)
    st.divider()

    chart_production(production_result)

    st.divider()

    st.subheader("Download Complete Analysis")

    excel_bytes = download_excel(tables)

    st.download_button(
        "Download All Seven Analysis Sections",
        data=excel_bytes,
        file_name="PLM_ERP_Intelligence_Analysis.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ============================================================
# BOM MATCHING PAGE
# ============================================================

elif page == "BOM Matching":

    st.title("BOM Matching: PLM EBOM vs ERP MBOM")

    chart_bom(bom_result)

    if not bom_result.empty:
        mismatch = bom_result[
            bom_result["Match_Status"] != "Matched"
        ]

        st.subheader("Components Requiring Attention")
        show_table(mismatch)

        download_csv(
            bom_result,
            "BOM_Matching_Analysis.csv"
        )


# ============================================================
# INVENTORY AND MRP PAGE
# ============================================================

elif page == "Inventory and MRP":

    st.title("Inventory and Material Requirements Planning")

    st.subheader("Inventory")

    chart_inventory(inventory_result)

    st.divider()

    st.subheader("MRP")

    chart_mrp(mrp_result)

    if not mrp_result.empty:
        download_csv(
            mrp_result,
            "MRP_Analysis.csv"
        )


# ============================================================
# PURCHASE ORDER PAGE
# ============================================================

elif page == "Purchase Order Risks":

    st.title("Purchase Order Delivery Risk Monitoring")

    chart_purchase_orders(po_result)

    if not po_result.empty:
        st.subheader("High-Risk Purchase Orders")

        high_risk = po_result[
            po_result["Delivery_Risk"] == "High"
        ]

        show_table(high_risk)

        download_csv(
            po_result,
            "Purchase_Order_Risk_Analysis.csv"
        )


# ============================================================
# ENGINEERING CHANGE PAGE
# ============================================================

elif page == "Engineering Change Impact":

    st.title("Engineering Change Impact Analysis")

    chart_eco(eco_result)

    if not eco_result.empty:
        st.subheader("Changes Requiring Material Review")

        high_impact = eco_result[
            eco_result["Change_Risk"] == "High"
        ]

        show_table(high_impact)

        download_csv(
            eco_result,
            "Engineering_Change_Impact.csv"
        )


# ============================================================
# SUPPLIER PAGE
# ============================================================

elif page == "Supplier Performance":

    st.title("Supplier Performance Monitoring")

    chart_suppliers(supplier_result)

    if not supplier_result.empty:
        st.subheader("Supplier Delay Records")

        delayed = supplier_result[
            supplier_result["Delay_Days"] > 0
        ]

        show_table(delayed)

        download_csv(
            supplier_result,
            "Supplier_Performance_Analysis.csv"
        )


# ============================================================
# PRODUCTION PAGE
# ============================================================

elif page == "Production Schedule":

    st.title("Production Schedule and Order Risk")

    chart_production(production_result)

    if not production_result.empty:
        st.subheader("High-Risk Production Orders")

        high_risk = production_result[
            production_result["Schedule_Risk"] == "High"
        ]

        show_table(high_risk)

        download_csv(
            production_result,
            "Production_Schedule_Analysis.csv"
        )


# ============================================================
# DATA EXPLORER
# ============================================================

elif page == "Data Explorer":

    st.title("Data Explorer")

    table_name = st.selectbox(
        "Select analysis table",
        list(tables.keys())
    )

    selected_table = tables[table_name]

    if selected_table.empty:
        st.info(
            "This analysis table is empty. "
            "Check whether the relevant sheet and required columns "
            "are present in the uploaded workbook."
        )
    else:
        st.write(
            f"Records: {len(selected_table):,} | "
            f"Columns: {len(selected_table.columns)}"
        )

        show_table(selected_table, height=500)

        download_csv(
            selected_table,
            f"{table_name}.csv"
        )


# ============================================================
# FOOTER
# ============================================================

st.markdown("""
<div class="footer">
    PLM–ERP Intelligence Dashboard<br>
    Developed by <b>TEJESHWINI KALEKAR</b>
</div>
""", unsafe_allow_html=True)
