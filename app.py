
# ================================================================
# PLM-ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWNI KALEKAR
# ================================================================

import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import hashlib
import json
import io
import os
import re

from datetime import datetime, date


# ================================================================
# PAGE CONFIGURATION
# ================================================================

st.set_page_config(
    page_title="PLM-ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# High-contrast theme colours
RED = "#B71C1C"
DARK_RED = "#7F0000"
AMBER = "#F9A825"
GREEN = "#1B5E20"
BLUE = "#1565C0"
DARK = "#263238"
GREY = "#607D8B"

DB_PATH = os.environ.get("DB_PATH", "plm_erp_reports.db")


# ================================================================
# CUSTOM CSS
# ================================================================

st.markdown("""
<style>
    .main {
        background-color: #F4F6F9;
    }

    .dashboard-header {
        background: linear-gradient(100deg, #263238, #37474F);
        padding: 25px;
        border-radius: 12px;
        color: white;
        margin-bottom: 20px;
    }

    .dashboard-header h1 {
        color: white;
        margin-bottom: 5px;
    }

    .dashboard-header p {
        color: #ECEFF1;
        margin-bottom: 0;
    }

    div[data-testid="stMetric"] {
        background: white;
        border-left: 5px solid #1565C0;
        padding: 15px;
        border-radius: 9px;
        box-shadow: 0 2px 6px rgba(0,0,0,0.08);
    }

    div[data-testid="stMetric"] label {
        color: #263238 !important;
    }

    .section-heading {
        color: #263238;
        font-size: 22px;
        font-weight: 700;
        padding-top: 12px;
        padding-bottom: 8px;
    }

    .footer {
        text-align: center;
        color: #607D8B;
        padding: 20px;
        font-size: 13px;
    }
</style>
""", unsafe_allow_html=True)


# ================================================================
# DATABASE AND AUTOMATIC SCHEMA MIGRATION
# ================================================================

def get_connection():

    conn = sqlite3.connect(
        DB_PATH,
        check_same_thread=False
    )

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id TEXT PRIMARY KEY,
            created_at TEXT,
            plm_filename TEXT,
            erp_filename TEXT,
            fingerprint TEXT,
            metrics_json TEXT,
            tables_json TEXT,
            plm_file BLOB,
            erp_file BLOB
        )
    """)

    existing_columns = {
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(reports)"
        ).fetchall()
    }

    required_columns = {
        "report_id": "TEXT",
        "created_at": "TEXT",
        "plm_filename": "TEXT",
        "erp_filename": "TEXT",
        "fingerprint": "TEXT",
        "metrics_json": "TEXT",
        "tables_json": "TEXT",
        "plm_file": "BLOB",
        "erp_file": "BLOB"
    }

    for column, data_type in required_columns.items():

        if column not in existing_columns:

            conn.execute(
                f"ALTER TABLE reports ADD COLUMN "
                f"{column} {data_type}"
            )

    # Preserve metrics from an older database version.
    if "metrics" in existing_columns:

        conn.execute("""
            UPDATE reports
            SET metrics_json = metrics
            WHERE metrics_json IS NULL
        """)

    conn.commit()

    return conn


def save_report(
    plm_filename,
    erp_filename,
    fingerprint,
    metrics,
    tables,
    plm_bytes,
    erp_bytes
):

    conn = get_connection()

    report_id = "RPT-" + fingerprint[:12]

    metrics_json = json.dumps(
        metrics,
        default=str
    )

    tables_json = json.dumps(
        tables,
        default=str
    )

    # Update an existing report with the same fingerprint.
    existing = conn.execute(
        "SELECT report_id FROM reports WHERE fingerprint=?",
        (fingerprint,)
    ).fetchone()

    if existing:

        conn.execute("""
            UPDATE reports
            SET created_at=?,
                plm_filename=?,
                erp_filename=?,
                metrics_json=?,
                tables_json=?,
                plm_file=?,
                erp_file=?
            WHERE fingerprint=?
        """, (
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            plm_filename,
            erp_filename,
            metrics_json,
            tables_json,
            plm_bytes,
            erp_bytes,
            fingerprint
        ))

    else:

        conn.execute("""
            INSERT INTO reports (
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
            metrics_json,
            tables_json,
            plm_bytes,
            erp_bytes
        ))

    conn.commit()
    conn.close()

    return report_id


def get_reports():

    conn = get_connection()

    rows = conn.execute("""
        SELECT
            report_id,
            created_at,
            plm_filename,
            erp_filename,
            fingerprint
        FROM reports
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()

    return rows


def load_report(report_id):

    conn = get_connection()

    row = conn.execute("""
        SELECT
            report_id,
            created_at,
            plm_filename,
            erp_filename,
            metrics_json,
            tables_json,
            plm_file,
            erp_file
        FROM reports
        WHERE report_id=?
    """, (report_id,)).fetchone()

    conn.close()

    if row is None:
        return None

    return row


def delete_report(report_id):

    conn = get_connection()

    conn.execute(
        "DELETE FROM reports WHERE report_id=?",
        (report_id,)
    )

    conn.commit()
    conn.close()


# ================================================================
# WORKBOOK READING
# ================================================================

def read_workbook(file_bytes):

    workbook = pd.ExcelFile(
        io.BytesIO(file_bytes)
    )

    sheets = {}

    for sheet_name in workbook.sheet_names:

        df = pd.read_excel(
            io.BytesIO(file_bytes),
            sheet_name=sheet_name
        )

        df.columns = [
            str(c).strip()
            for c in df.columns
        ]

        sheets[sheet_name] = df.dropna(
            how="all"
        )

    return sheets


def clean_name(value):

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower()
    )


def find_column(df, aliases):

    if df is None or df.empty:
        return None

    lookup = {
        clean_name(column): column
        for column in df.columns
    }

    for alias in aliases:

        key = clean_name(alias)

        if key in lookup:
            return lookup[key]

    return None


def find_sheet(sheets, keywords):

    for sheet_name, df in sheets.items():

        name = clean_name(sheet_name)

        if any(
            clean_name(keyword) in name
            for keyword in keywords
        ):

            if not df.empty:
                return df.copy()

    for df in sheets.values():

        if not df.empty:
            return df.copy()

    return pd.DataFrame()


def number_column(df, aliases, default=0):

    column = find_column(df, aliases)

    if column is None:
        return pd.Series(default, index=df.index)

    return pd.to_numeric(
        df[column],
        errors="coerce"
    ).fillna(default)


def text_column(df, aliases, default="Unknown"):

    column = find_column(df, aliases)

    if column is None:
        return pd.Series(default, index=df.index)

    return df[column].fillna(default).astype(str)


def date_column(df, aliases):

    column = find_column(df, aliases)

    if column is None:
        return pd.Series(
            pd.NaT,
            index=df.index
        )

    return pd.to_datetime(
        df[column],
        errors="coerce"
    )


def metric(items):

    if not items:
        return

    columns = st.columns(len(items))

    for column, (label, value) in zip(columns, items):

        column.metric(
            label,
            value
        )


# ================================================================
# DATA PREPARATION
# ================================================================

def prepare_data(plm_sheets, erp_sheets):

    plm_ebom = find_sheet(
        plm_sheets,
        ["ebom", "bom", "engineering", "component"]
    )

    erp_mbom = find_sheet(
        erp_sheets,
        ["mbom", "bom", "manufacturing"]
    )

    inventory = find_sheet(
        erp_sheets,
        ["inventory", "stock", "warehouse"]
    )

    mrp = find_sheet(
        erp_sheets,
        ["mrp", "materialrequirement", "planning"]
    )

    purchase = find_sheet(
        erp_sheets,
        ["purchaseorder", "purchase", "po"]
    )

    supplier = find_sheet(
        erp_sheets,
        ["supplier", "vendor", "deliveryperformance"]
    )

    production = find_sheet(
        erp_sheets,
        ["production", "workorder", "manufacturingorder"]
    )

    eco = find_sheet(
        plm_sheets,
        ["eco", "engineeringchange", "changeorder", "revision"]
    )

    return {
        "EBOM": plm_ebom,
        "MBOM": erp_mbom,
        "Inventory": inventory,
        "MRP": mrp,
        "Purchase Orders": purchase,
        "Suppliers": supplier,
        "Production": production,
        "ECO": eco
    }


# ================================================================
# 1. EBOM - MBOM COMPARISON
# ================================================================

def analyze_bom(data):

    ebom = data["EBOM"].copy()
    mbom = data["MBOM"].copy()

    id_aliases = [
        "Component_ID", "Item_ID", "Part_Number",
        "Material_ID", "Item_Code", "Component"
    ]

    qty_aliases = [
        "Quantity", "Qty", "BOM_Qty",
        "Component_Qty", "Required_Qty"
    ]

    if ebom.empty or mbom.empty:
        return pd.DataFrame()

    plm_id = find_column(ebom, id_aliases)
    erp_id = find_column(mbom, id_aliases)

    if not plm_id or not erp_id:
        return pd.DataFrame()

    plm_qty = find_column(ebom, qty_aliases)
    erp_qty = find_column(mbom, qty_aliases)

    if not plm_qty or not erp_qty:
        return pd.DataFrame()

    left = ebom[[plm_id, plm_qty]].copy()
    right = mbom[[erp_id, erp_qty]].copy()

    left.columns = ["Component_ID", "EBOM_Qty"]
    right.columns = ["Component_ID", "MBOM_Qty"]

    left["EBOM_Qty"] = pd.to_numeric(
        left["EBOM_Qty"],
        errors="coerce"
    )

    right["MBOM_Qty"] = pd.to_numeric(
        right["MBOM_Qty"],
        errors="coerce"
    )

    left = left.groupby(
        "Component_ID",
        as_index=False
    )["EBOM_Qty"].sum()

    right = right.groupby(
        "Component_ID",
        as_index=False
    )["MBOM_Qty"].sum()

    result = left.merge(
        right,
        on="Component_ID",
        how="outer"
    )

    result["EBOM_Qty"] = result["EBOM_Qty"].fillna(0)
    result["MBOM_Qty"] = result["MBOM_Qty"].fillna(0)

    result["Quantity_Difference"] = (
        result["MBOM_Qty"] - result["EBOM_Qty"]
    )

    result["BOM_Status"] = result[
        "Quantity_Difference"
    ].apply(
        lambda x: "Matched" if x == 0 else "Mismatch"
    )

    return result


# ================================================================
# 2. INVENTORY RISK
# ================================================================

def analyze_inventory(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    stock_col = find_column(
        result,
        ["Available_Stock", "Stock_Qty", "Quantity_On_Hand",
         "Current_Stock", "Available_Qty", "Stock"]
    )

    reorder_col = find_column(
        result,
        ["Reorder_Level", "Safety_Stock", "Minimum_Stock",
         "Min_Stock"]
    )

    if not stock_col or not reorder_col:
        return pd.DataFrame()

    result["Available_Stock"] = pd.to_numeric(
        result[stock_col],
        errors="coerce"
    )

    result["Reorder_Level"] = pd.to_numeric(
        result[reorder_col],
        errors="coerce"
    )

    result["Inventory_Risk"] = result.apply(
        lambda row:
            "High" if pd.notna(row["Available_Stock"])
            and pd.notna(row["Reorder_Level"])
            and row["Available_Stock"] < row["Reorder_Level"]
            else "Normal",
        axis=1
    )

    return result


# ================================================================
# 3. MRP SHORTAGE AND MATERIAL COVERAGE
# ================================================================

def analyze_mrp(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    required_col = find_column(
        result,
        ["Required_Qty", "Requirement_Qty",
         "Demand_Qty", "Total_Requirement"]
    )

    available_col = find_column(
        result,
        ["Available_Qty", "Available_Stock",
         "Stock_Qty", "Available"]
    )

    if not required_col or not available_col:
        return pd.DataFrame()

    result["Required_Qty"] = pd.to_numeric(
        result[required_col],
        errors="coerce"
    )

    result["Available_Qty"] = pd.to_numeric(
        result[available_col],
        errors="coerce"
    )

    result["Shortage_Qty"] = (
        result["Required_Qty"] -
        result["Available_Qty"]
    ).clip(lower=0)

    result["MRP_Status"] = result.apply(
        lambda row:
            "Shortage"
            if pd.notna(row["Shortage_Qty"])
            and row["Shortage_Qty"] > 0
            else "Covered",
        axis=1
    )

    return result


# ================================================================
# 4. PURCHASE ORDER DELIVERY RISK
# ================================================================

def analyze_purchase(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    due_col = find_column(
        result,
        ["Expected_Delivery_Date", "Due_Date",
         "Required_Date", "Delivery_Date",
         "Promised_Date"]
    )

    actual_col = find_column(
        result,
        ["Actual_Delivery_Date", "Received_Date",
         "Actual_Date"]
    )

    status_col = find_column(
        result,
        ["Status", "Delivery_Status", "PO_Status"]
    )

    today = pd.Timestamp(date.today())

    if due_col:

        result["Expected_Delivery_Date"] = pd.to_datetime(
            result[due_col],
            errors="coerce"
        )

        if actual_col:

            result["Actual_Delivery_Date"] = pd.to_datetime(
                result[actual_col],
                errors="coerce"
            )

            result["Delivery_Risk"] = result.apply(
                lambda row:
                    "Delayed"
                    if pd.notna(row["Actual_Delivery_Date"])
                    and pd.notna(row["Expected_Delivery_Date"])
                    and row["Actual_Delivery_Date"] >
                    row["Expected_Delivery_Date"]
                    else (
                        "Overdue"
                        if pd.isna(row["Actual_Delivery_Date"])
                        and pd.notna(row["Expected_Delivery_Date"])
                        and row["Expected_Delivery_Date"] < today
                        else "On Track"
                    ),
                axis=1
            )

        else:

            result["Delivery_Risk"] = result[
                "Expected_Delivery_Date"
            ].apply(
                lambda d:
                    "Overdue"
                    if pd.notna(d) and d < today
                    else "On Track"
                    if pd.notna(d)
                    else "Date Missing"
            )

    elif status_col:

        result["Delivery_Risk"] = result[
            status_col
        ].astype(str)

    else:

        return pd.DataFrame()

    return result


# ================================================================
# 5. ENGINEERING CHANGE IMPACT
# ================================================================

def analyze_eco(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    old_col = find_column(
        result,
        ["Old_Revision", "Previous_Revision",
         "From_Revision", "Old_Rev"]
    )

    new_col = find_column(
        result,
        ["New_Revision", "Current_Revision",
         "To_Revision", "New_Rev"]
    )

    if old_col and new_col:

        result["Revision_Changed"] = (
            result[old_col].astype(str) !=
            result[new_col].astype(str)
        )

        result["ECO_Impact"] = result[
            "Revision_Changed"
        ].apply(
            lambda x:
                "Change Detected" if x
                else "No Revision Change"
        )

    else:

        status_col = find_column(
            result,
            ["Status", "ECO_Status", "Change_Status"]
        )

        if status_col:
            result["ECO_Impact"] = result[
                status_col
            ].astype(str)
        else:
            result["ECO_Impact"] = "Impact Not Classified"

    return result


# ================================================================
# 6. SUPPLIER PERFORMANCE
# ================================================================

def analyze_supplier(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    ontime_col = find_column(
        result,
        ["On_Time_Delivery_Percentage",
         "On_Time_Rate", "OTD_Percentage",
         "Delivery_Performance", "On_Time_Percentage"]
    )

    if ontime_col:

        result["On_Time_Percentage"] = pd.to_numeric(
            result[ontime_col],
            errors="coerce"
        )

        result["Supplier_Risk"] = result[
            "On_Time_Percentage"
        ].apply(
            lambda x:
                "High" if pd.notna(x) and x < 70
                else "Medium" if pd.notna(x) and x < 90
                else "Low" if pd.notna(x)
                else "Not Available"
        )

    else:

        result["Supplier_Risk"] = "Performance Data Missing"

    return result


# ================================================================
# 7. PRODUCTION SCHEDULE RISK
# ================================================================

def analyze_production(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    due_col = find_column(
        result,
        ["Planned_Completion_Date", "Due_Date",
         "Required_Date", "Scheduled_Date",
         "Production_Due_Date"]
    )

    actual_col = find_column(
        result,
        ["Actual_Completion_Date", "Completed_Date",
         "Actual_Date"]
    )

    status_col = find_column(
        result,
        ["Status", "Production_Status",
         "Order_Status"]
    )

    today = pd.Timestamp(date.today())

    if not due_col:
        return pd.DataFrame()

    result["Planned_Completion_Date"] = pd.to_datetime(
        result[due_col],
        errors="coerce"
    )

    result["Production_Risk"] = "On Track"

    if status_col:

        completed = result[status_col].astype(str).str.lower().isin(
            ["completed", "closed", "complete"]
        )

    else:

        completed = pd.Series(
            False,
            index=result.index
        )

    if actual_col:

        result["Actual_Completion_Date"] = pd.to_datetime(
            result[actual_col],
            errors="coerce"
        )

        delayed = (
            result["Actual_Completion_Date"].notna()
            & result["Planned_Completion_Date"].notna()
            & (
                result["Actual_Completion_Date"] >
                result["Planned_Completion_Date"]
            )
        )

        result.loc[delayed, "Production_Risk"] = "Delayed"

    overdue = (
        result["Planned_Completion_Date"].notna()
        & (result["Planned_Completion_Date"] < today)
        & ~completed
    )

    result.loc[overdue, "Production_Risk"] = "Overdue"

    result.loc[completed, "Production_Risk"] = "Completed"

    return result


# ================================================================
# CHART HELPERS
# ================================================================

def show_status_chart(df, column, title):

    if df.empty or column not in df.columns:
        st.info("No suitable data available for this chart.")
        return

    counts = (
        df[column]
        .fillna("Unknown")
        .astype(str)
        .value_counts()
        .reset_index()
    )

    counts.columns = ["Status", "Count"]

    fig = px.bar(
        counts,
        x="Status",
        y="Count",
        color="Status",
        title=title,
        color_discrete_map={
            "High": RED,
            "Overdue": RED,
            "Delayed": RED,
            "Shortage": RED,
            "Mismatch": RED,
            "Medium": AMBER,
            "On Track": GREEN,
            "Normal": GREEN,
            "Low": GREEN,
            "Covered": GREEN,
            "Matched": GREEN,
            "Completed": BLUE
        },
        text="Count"
    )

    fig.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font_color=DARK
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )


def show_table(df, title):

    st.markdown(
        f'<div class="section-heading">{title}</div>',
        unsafe_allow_html=True
    )

    if df.empty:
        st.warning("No matching data or required columns were found.")
    else:
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )


# ================================================================
# DASHBOARD HEADER
# ================================================================

st.markdown("""
<div class="dashboard-header">
    <h1>📊 PLM–ERP INTELLIGENCE DASHBOARD</h1>
    <p>Integrated Engineering, Material Planning and Operational Risk Monitoring</p>
    <p><b>Developed by TEJESHWNI KALEKAR</b></p>
</div>
""", unsafe_allow_html=True)


# ================================================================
# SIDEBAR NAVIGATION
# ================================================================

page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Executive Dashboard",
        "Upload PLM & ERP Data",
        "BOM Comparison",
        "Inventory Risk",
        "MRP Analysis",
        "Purchase Order Risk",
        "ECO Impact",
        "Supplier Performance",
        "Production Risk",
        "Data Explorer",
        "Saved Reports & History"
    ]
)


# ================================================================
# FILE UPLOAD
# ================================================================

if "plm_sheets" not in st.session_state:
    st.session_state.plm_sheets = None

if "erp_sheets" not in st.session_state:
    st.session_state.erp_sheets = None

if "plm_bytes" not in st.session_state:
    st.session_state.plm_bytes = None

if "erp_bytes" not in st.session_state:
    st.session_state.erp_bytes = None

if "plm_filename" not in st.session_state:
    st.session_state.plm_filename = ""

if "erp_filename" not in st.session_state:
    st.session_state.erp_filename = ""


if page == "Upload PLM & ERP Data":

    st.header("Upload PLM and ERP Workbooks")

    st.write(
        "Upload one PLM Excel workbook and one ERP Excel workbook. "
        "Each workbook can contain multiple sheets."
    )

    col1, col2 = st.columns(2)

    with col1:

        plm_file = st.file_uploader(
            "Upload PLM Workbook",
            type=["xlsx", "xls"],
            key="plm_upload"
        )

    with col2:

        erp_file = st.file_uploader(
            "Upload ERP Workbook",
            type=["xlsx", "xls"],
            key="erp_upload"
        )

    if st.button(
        "PROCESS PLM AND ERP DATA",
        type="primary",
        use_container_width=True
    ):

        if plm_file is None or erp_file is None:

            st.error(
                "Please upload both PLM and ERP workbooks."
            )

        else:

            try:

                plm_bytes = plm_file.getvalue()
                erp_bytes = erp_file.getvalue()

                plm_sheets = read_workbook(plm_bytes)
                erp_sheets = read_workbook(erp_bytes)

                st.session_state.plm_sheets = plm_sheets
                st.session_state.erp_sheets = erp_sheets

                st.session_state.plm_bytes = plm_bytes
                st.session_state.erp_bytes = erp_bytes

                st.session_state.plm_filename = plm_file.name
                st.session_state.erp_filename = erp_file.name

                fingerprint = hashlib.sha256(
                    plm_bytes + erp_bytes
                ).hexdigest()

                data = prepare_data(
                    plm_sheets,
                    erp_sheets
                )

                bom = analyze_bom(data)
                inventory = analyze_inventory(data["Inventory"])
                mrp = analyze_mrp(data["MRP"])
                purchase = analyze_purchase(data["Purchase Orders"])
                eco = analyze_eco(data["ECO"])
                supplier = analyze_supplier(data["Suppliers"])
                production = analyze_production(data["Production"])

                metrics_data = {
                    "PLM_Sheets": len(plm_sheets),
                    "ERP_Sheets": len(erp_sheets),
                    "BOM_Mismatches": int(
                        (bom["BOM_Status"] == "Mismatch").sum()
                    ) if not bom.empty else 0,
                    "Inventory_High_Risk": int(
                        (inventory["Inventory_Risk"] == "High").sum()
                    ) if not inventory.empty else 0,
                    "MRP_Shortages": int(
                        (mrp["MRP_Status"] == "Shortage").sum()
                    ) if not mrp.empty else 0,
                    "PO_Delays": int(
                        purchase["Delivery_Risk"].isin(
                            ["Delayed", "Overdue"]
                        ).sum()
                    ) if not purchase.empty else 0,
                    "Production_Risks": int(
                        production["Production_Risk"].isin(
                            ["Delayed", "Overdue"]
                        ).sum()
                    ) if not production.empty else 0
                }

                tables_data = {
                    "BOM": bom.to_dict("records"),
                    "Inventory": inventory.to_dict("records"),
                    "MRP": mrp.to_dict("records"),
                    "Purchase": purchase.to_dict("records"),
                    "ECO": eco.to_dict("records"),
                    "Supplier": supplier.to_dict("records"),
                    "Production": production.to_dict("records")
                }

                report_id = save_report(
                    plm_file.name,
                    erp_file.name,
                    fingerprint,
                    metrics_data,
                    tables_data,
                    plm_bytes,
                    erp_bytes
                )

                st.success(
                    f"Data processed successfully. Report ID: {report_id}"
                )

                st.info(
                    "Open Executive Dashboard from the sidebar "
                    "to view all seven analysis areas."
                )

            except Exception as e:

                st.error(
                    f"Unable to process workbooks: {e}"
                )


# ================================================================
# LOAD CURRENT SESSION DATA
# ================================================================

data = None
bom = pd.DataFrame()
inventory = pd.DataFrame()
mrp = pd.DataFrame()
purchase = pd.DataFrame()
eco = pd.DataFrame()
supplier = pd.DataFrame()
production = pd.DataFrame()

if (
    st.session_state.plm_sheets is not None
    and st.session_state.erp_sheets is not None
):

    data = prepare_data(
        st.session_state.plm_sheets,
        st.session_state.erp_sheets
    )

    bom = analyze_bom(data)
    inventory = analyze_inventory(data["Inventory"])
    mrp = analyze_mrp(data["MRP"])
    purchase = analyze_purchase(data["Purchase Orders"])
    eco = analyze_eco(data["ECO"])
    supplier = analyze_supplier(data["Suppliers"])
    production = analyze_production(data["Production"])


# ================================================================
# EXECUTIVE DASHBOARD - ALL SEVEN VISUALS
# ================================================================

if page == "Executive Dashboard":

    st.header("Executive Dashboard")

    if data is None:

        st.warning(
            "Please upload and process your PLM and ERP workbooks first."
        )

        st.info(
            "Go to Upload PLM & ERP Data in the sidebar."
        )

    else:

        st.caption(
            f"PLM: {st.session_state.plm_filename} | "
            f"ERP: {st.session_state.erp_filename}"
        )

        st.subheader("Operational KPI Summary")

        metric([
            ("BOM Mismatches",
             int((bom["BOM_Status"] == "Mismatch").sum())
             if not bom.empty else 0),

            ("Inventory High Risks",
             int((inventory["Inventory_Risk"] == "High").sum())
             if not inventory.empty else 0),

            ("MRP Shortages",
             int((mrp["MRP_Status"] == "Shortage").sum())
             if not mrp.empty else 0),

            ("PO Delivery Risks",
             int(purchase["Delivery_Risk"].isin(
                 ["Delayed", "Overdue"]
             ).sum()) if not purchase.empty else 0)
        ])

        metric([
            ("ECO Records", len(eco)),
            ("Supplier Records", len(supplier)),
            ("Production Records", len(production))
        ])

        st.divider()

        st.subheader("Seven Integrated Intelligence Modules")

        c1, c2 = st.columns(2)

        with c1:
            show_status_chart(
                bom,
                "BOM_Status",
                "1. EBOM–MBOM Matching"
            )

        with c2:
            show_status_chart(
                inventory,
                "Inventory_Risk",
                "2. Inventory Risk"
            )

        c3, c4 = st.columns(2)

        with c3:
            show_status_chart(
                mrp,
                "MRP_Status",
                "3. MRP Shortage and Coverage"
            )

        with c4:
            show_status_chart(
                purchase,
                "Delivery_Risk",
                "4. Purchase Order Delivery Risk"
            )

        c5, c6 = st.columns(2)

        with c5:
            show_status_chart(
                eco,
                "ECO_Impact",
                "5. Engineering Change Impact"
            )

        with c6:
            show_status_chart(
                supplier,
                "Supplier_Risk",
                "6. Supplier Performance"
            )

        show_status_chart(
            production,
            "Production_Risk",
            "7. Production Schedule Risk"
        )

        st.divider()

        st.subheader("Priority Alerts")

        alerts = []

        if not bom.empty:
            count = int(
                (bom["BOM_Status"] == "Mismatch").sum()
            )
            if count:
                alerts.append(
                    f"🔴 {count} EBOM–MBOM quantity mismatches detected."
                )

        if not inventory.empty:
            count = int(
                (inventory["Inventory_Risk"] == "High").sum()
            )
            if count:
                alerts.append(
                    f"🔴 {count} inventory records are below reorder level."
                )

        if not mrp.empty:
            count = int(
                (mrp["MRP_Status"] == "Shortage").sum()
            )
            if count:
                alerts.append(
                    f"🔴 {count} MRP records have material shortages."
                )

        if not purchase.empty:
            count = int(
                purchase["Delivery_Risk"].isin(
                    ["Delayed", "Overdue"]
                ).sum()
            )
            if count:
                alerts.append(
                    f"🟠 {count} purchase orders are delayed or overdue."
                )

        if not production.empty:
            count = int(
                production["Production_Risk"].isin(
                    ["Delayed", "Overdue"]
                ).sum()
            )
            if count:
                alerts.append(
                    f"🔴 {count} production orders are delayed or overdue."
                )

        if alerts:

            for alert in alerts:
                st.warning(alert)

        else:

            st.success(
                "No priority alerts identified in the available data."
            )


# ================================================================
# INDIVIDUAL ANALYSIS PAGES
# ================================================================

elif page == "BOM Comparison":

    st.header("1. EBOM–MBOM Matching")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(bom, "BOM Quantity Comparison")

        if not bom.empty:
            show_status_chart(
                bom,
                "BOM_Status",
                "BOM Matching Status"
            )


elif page == "Inventory Risk":

    st.header("2. Inventory Risk Analysis")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(inventory, "Inventory Details")

        if not inventory.empty:
            show_status_chart(
                inventory,
                "Inventory_Risk",
                "Inventory Risk Distribution"
            )


elif page == "MRP Analysis":

    st.header("3. Material Requirements Planning")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(mrp, "MRP Material Shortage Analysis")

        if not mrp.empty:

            metric([
                ("Total Shortage Quantity",
                 round(mrp["Shortage_Qty"].sum(), 2)),
                ("Shortage Records",
                 int((mrp["MRP_Status"] == "Shortage").sum())),
                ("Covered Records",
                 int((mrp["MRP_Status"] == "Covered").sum()))
            ])

            show_status_chart(
                mrp,
                "MRP_Status",
                "MRP Coverage Status"
            )


elif page == "Purchase Order Risk":

    st.header("4. Procurement and Delivery Risk")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(purchase, "Purchase Order Delivery Details")

        if not purchase.empty:
            show_status_chart(
                purchase,
                "Delivery_Risk",
                "Purchase Order Delivery Risk"
            )


elif page == "ECO Impact":

    st.header("5. Engineering Change Impact")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(eco, "Engineering Change Records")

        if not eco.empty:
            show_status_chart(
                eco,
                "ECO_Impact",
                "Engineering Change Impact"
            )


elif page == "Supplier Performance":

    st.header("6. Supplier Performance Analysis")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(supplier, "Supplier Performance Records")

        if not supplier.empty:
            show_status_chart(
                supplier,
                "Supplier_Risk",
                "Supplier Performance Risk"
            )


elif page == "Production Risk":

    st.header("7. Production Schedule Risk")

    if data is None:
        st.warning("Upload and process your workbooks first.")
    else:
        show_table(production, "Production Order Schedule")

        if not production.empty:
            show_status_chart(
                production,
                "Production_Risk",
                "Production Schedule Risk"
            )


# ================================================================
# DATA EXPLORER
# ================================================================

elif page == "Data Explorer":

    st.header("PLM and ERP Data Explorer")

    if data is None:

        st.warning("Upload and process your workbooks first.")

    else:

        source = st.selectbox(
            "Select data category",
            list(data.keys())
        )

        selected_df = data[source]

        show_table(
            selected_df,
            f"{source} Data"
        )

        if not selected_df.empty:

            csv_data = selected_df.to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "Download Selected Data as CSV",
                data=csv_data,
                file_name=f"{source}_data.csv",
                mime="text/csv"
            )


# ================================================================
# SAVED REPORTS AND HISTORY
# ================================================================

elif page == "Saved Reports & History":

    st.header("Saved Reports & History")

    try:

        reports = get_reports()

        if not reports:

            st.info(
                "No saved reports are available yet. "
                "Upload and process your workbooks first."
            )

        else:

            report_df = pd.DataFrame(
                reports,
                columns=[
                    "Report ID",
                    "Created At",
                    "PLM Workbook",
                    "ERP Workbook",
                    "Fingerprint"
                ]
            )

            st.dataframe(
                report_df.drop(columns=["Fingerprint"]),
                use_container_width=True,
                hide_index=True
            )

            report_ids = [
                row[0]
                for row in reports
            ]

            selected_id = st.selectbox(
                "Select a report",
                report_ids
            )

            selected_report = load_report(
                selected_id
            )

            if selected_report:

                st.subheader(
                    f"Report Details: {selected_id}"
                )

                st.write(
                    f"Created: {selected_report[1]}"
                )

                st.write(
                    f"PLM file: {selected_report[2]}"
                )

                st.write(
                    f"ERP file: {selected_report[3]}"
                )

                try:

                    metrics_data = json.loads(
                        selected_report[4] or "{}"
                    )

                    tables_data = json.loads(
                        selected_report[5] or "{}"
                    )

                    st.subheader("Saved KPI Summary")

                    metric([
                        (key.replace("_", " "), value)
                        for key, value in metrics_data.items()
                    ])

                    st.subheader("Saved Analysis Tables")

                    for table_name, records in tables_data.items():

                        if records:

                            with st.expander(table_name):

                                st.dataframe(
                                    pd.DataFrame(records),
                                    use_container_width=True,
                                    hide_index=True
                                )

                except Exception as e:

                    st.error(
                        f"Unable to read saved report details: {e}"
                    )

                download_col1, download_col2 = st.columns(2)

                with download_col1:

                    if selected_report[6]:

                        st.download_button(
                            "Download PLM Workbook",
                            data=selected_report[6],
                            file_name=selected_report[2],
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )

                with download_col2:

                    if selected_report[7]:

                        st.download_button(
                            "Download ERP Workbook",
                            data=selected_report[7],
                            file_name=selected_report[3],
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        )

                st.divider()

                confirm_delete = st.checkbox(
                    "I confirm that I want to delete this saved report."
                )

                if st.button(
                    "Delete Selected Report",
                    disabled=not confirm_delete
                ):

                    delete_report(selected_id)

                    st.success("Report deleted.")

                    st.rerun()

    except Exception as e:

        st.error(
            f"Report history error: {e}"
        )


# ================================================================
# FOOTER
# ================================================================

st.markdown("""
<div class="footer">
    PLM–ERP Intelligence Dashboard |
    Developed by TEJESHWNI KALEKAR
</div>
""", unsafe_allow_html=True)
