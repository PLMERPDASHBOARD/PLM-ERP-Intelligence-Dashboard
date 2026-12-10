
# ============================================================
# PLM-ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWNI KALEKAR
# ============================================================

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


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="PLM-ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide"
)

RED = "#B71C1C"
AMBER = "#F9A825"
GREEN = "#1B5E20"
BLUE = "#1565C0"
DARK = "#263238"

DB_PATH = os.environ.get("DB_PATH", "plm_erp_reports.db")


# ============================================================
# DESIGN
# ============================================================

st.markdown("""
<style>
.main {background-color:#F4F6F9;}

.dashboard-header {
    background:linear-gradient(100deg,#263238,#37474F);
    padding:25px;
    border-radius:12px;
    color:white;
    margin-bottom:20px;
}

.dashboard-header h1 {color:white;}
.dashboard-header p {color:#ECEFF1;}

div[data-testid="stMetric"] {
    background:white;
    border-left:5px solid #1565C0;
    padding:14px;
    border-radius:9px;
}

.footer {
    text-align:center;
    color:#607D8B;
    padding:20px;
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# DATABASE WITH AUTOMATIC MIGRATION
# ============================================================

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

    existing = {
        row[1] for row in
        conn.execute("PRAGMA table_info(reports)").fetchall()
    }

    required = {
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

    for name, dtype in required.items():
        if name not in existing:
            conn.execute(
                f"ALTER TABLE reports ADD COLUMN {name} {dtype}"
            )

    if "metrics" in existing:
        conn.execute("""
            UPDATE reports
            SET metrics_json=metrics
            WHERE metrics_json IS NULL
        """)

    conn.commit()
    return conn


def save_report(
    plm_name, erp_name, fingerprint,
    metrics, tables, plm_bytes, erp_bytes
):

    conn = get_connection()

    report_id = "RPT-" + fingerprint[:12]

    existing = conn.execute(
        "SELECT report_id FROM reports WHERE fingerprint=?",
        (fingerprint,)
    ).fetchone()

    values = (
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        plm_name,
        erp_name,
        json.dumps(metrics, default=str),
        json.dumps(tables, default=str),
        plm_bytes,
        erp_bytes
    )

    if existing:

        conn.execute("""
            UPDATE reports SET
                created_at=?,
                plm_filename=?,
                erp_filename=?,
                metrics_json=?,
                tables_json=?,
                plm_file=?,
                erp_file=?
            WHERE fingerprint=?
        """, values + (fingerprint,))

    else:

        conn.execute("""
            INSERT INTO reports (
                report_id, created_at,
                plm_filename, erp_filename,
                fingerprint, metrics_json,
                tables_json, plm_file, erp_file
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            report_id,
            values[0], values[1], values[2],
            fingerprint, values[3], values[4],
            values[5], values[6]
        ))

    conn.commit()
    conn.close()

    return report_id


def get_reports():

    conn = get_connection()

    rows = conn.execute("""
        SELECT report_id, created_at,
               plm_filename, erp_filename
        FROM reports
        ORDER BY created_at DESC
    """).fetchall()

    conn.close()
    return rows


def load_report(report_id):

    conn = get_connection()

    row = conn.execute("""
        SELECT report_id, created_at,
               plm_filename, erp_filename,
               metrics_json, tables_json,
               plm_file, erp_file
        FROM reports
        WHERE report_id=?
    """, (report_id,)).fetchone()

    conn.close()
    return row


def delete_report(report_id):

    conn = get_connection()

    conn.execute(
        "DELETE FROM reports WHERE report_id=?",
        (report_id,)
    )

    conn.commit()
    conn.close()


# ============================================================
# COLUMN AND SHEET DETECTION
# ============================================================

def clean_name(value):

    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower()
    )


def find_column(df, aliases):

    if df is None or df.empty:
        return None

    columns = {
        clean_name(c): c for c in df.columns
    }

    for alias in aliases:

        key = clean_name(alias)

        if key in columns:
            return columns[key]

    return None


def find_sheet(sheets, keywords, required_columns=None):

    # First search by sheet name.
    for name, df in sheets.items():

        cleaned = clean_name(name)

        if any(clean_name(k) in cleaned for k in keywords):
            if not df.empty:
                return df.copy()

    # If the sheet name differs, identify it by column headings.
    if required_columns:

        for name, df in sheets.items():

            if df.empty:
                continue

            found = all(
                find_column(df, aliases) is not None
                for aliases in required_columns
            )

            if found:
                return df.copy()

    return pd.DataFrame()


def number_column(df, aliases):

    col = find_column(df, aliases)

    if col is None:
        return pd.Series(float("nan"), index=df.index)

    return pd.to_numeric(df[col], errors="coerce")


def read_workbook(file_bytes):

    workbook = pd.ExcelFile(io.BytesIO(file_bytes))

    sheets = {}

    for name in workbook.sheet_names:

        df = pd.read_excel(
            io.BytesIO(file_bytes),
            sheet_name=name
        )

        df.columns = [
            str(c).strip() for c in df.columns
        ]

        sheets[name] = df.dropna(how="all")

    return sheets


# ============================================================
# COLUMN ALIASES
# ============================================================

ID_COLUMNS = [
    "Component_ID", "Item_ID", "Part_Number",
    "Material_ID", "Item_Code", "Component",
    "Product_Code", "Item"
]

QTY_COLUMNS = [
    "Quantity", "Qty", "BOM_Qty",
    "Component_Qty", "Required_Qty",
    "Required_Quantity", "Item_Qty"
]

STOCK_COLUMNS = [
    "Available_Stock", "Stock_Qty",
    "Quantity_On_Hand", "Current_Stock",
    "Available_Qty", "Stock",
    "Current_Quantity", "On_Hand_Qty",
    "Qty_On_Hand", "Closing_Stock",
    "Balance_Qty", "Inventory_Qty",
    "Available_Quantity", "Stock_Quantity",
    "Actual_Stock", "Total_Stock",
    "Warehouse_Stock", "Opening_Stock"
]

REORDER_COLUMNS = [
    "Reorder_Level", "Safety_Stock",
    "Minimum_Stock", "Min_Stock",
    "Reorder_Point", "Minimum_Quantity",
    "Safety_Stock_Qty", "Reorder_Qty"
]

REQUIRED_COLUMNS = [
    "Required_Qty", "Requirement_Qty",
    "Demand_Qty", "Total_Requirement",
    "Gross_Requirement", "Planned_Qty",
    "Total_Required_Qty", "MRP_Qty",
    "Required_Quantity", "Net_Requirement",
    "Gross_Requirement_Qty", "Demand",
    "Total_Demand", "Production_Requirement"
]

AVAILABLE_COLUMNS = [
    "Available_Qty", "Available_Stock",
    "Stock_Qty", "Available",
    "On_Hand_Qty", "Current_Stock",
    "Inventory_Qty", "Available_Quantity",
    "Stock_Available", "Projected_Available",
    "Free_Stock", "Net_Available",
    "Warehouse_Stock"
]

DUE_COLUMNS = [
    "Planned_Completion_Date", "Due_Date",
    "Required_Date", "Scheduled_Date",
    "Production_Due_Date", "Delivery_Date",
    "Planned_Date", "End_Date",
    "Target_Completion_Date", "Start_Date",
    "Planned_End_Date", "Expected_Completion_Date",
    "Production_Date", "Schedule_Date"
]

ACTUAL_DATE_COLUMNS = [
    "Actual_Completion_Date", "Completed_Date",
    "Actual_Date", "Actual_Finish_Date",
    "Completion_Date", "Finished_Date"
]


# ============================================================
# FIND WORKBOOK SHEETS
# ============================================================

def prepare_data(plm_sheets, erp_sheets):

    return {

        "EBOM": find_sheet(
            plm_sheets,
            ["ebom", "engineeringbom", "engineeringbill"],
            [ID_COLUMNS, QTY_COLUMNS]
        ),

        "MBOM": find_sheet(
            erp_sheets,
            ["mbom", "manufacturingbom", "manufacturingbill"],
            [ID_COLUMNS, QTY_COLUMNS]
        ),

        "Inventory": find_sheet(
            erp_sheets,
            ["inventory", "stock", "warehouse"],
            [STOCK_COLUMNS]
        ),

        "MRP": find_sheet(
            erp_sheets,
            ["mrp", "materialrequirement", "planning"],
            [REQUIRED_COLUMNS, AVAILABLE_COLUMNS]
        ),

        "Purchase": find_sheet(
            erp_sheets,
            ["purchaseorder", "purchase", "po"],
            [[
                "Expected_Delivery_Date", "Due_Date",
                "Required_Date", "Delivery_Date"
            ]]
        ),

        "Supplier": find_sheet(
            erp_sheets,
            ["supplier", "vendor", "deliveryperformance"]
        ),

        "Production": find_sheet(
            erp_sheets,
            ["production", "workorder", "manufacturingorder"],
            [DUE_COLUMNS]
        ),

        "ECO": find_sheet(
            plm_sheets,
            ["eco", "engineeringchange", "changeorder", "revision"]
        )
    }


# ============================================================
# 1. EBOM - MBOM ANALYSIS
# ============================================================

def analyze_bom(data):

    a = data["EBOM"].copy()
    b = data["MBOM"].copy()

    if a.empty or b.empty:
        return pd.DataFrame()

    aid = find_column(a, ID_COLUMNS)
    bid = find_column(b, ID_COLUMNS)

    aq = find_column(a, QTY_COLUMNS)
    bq = find_column(b, QTY_COLUMNS)

    if not all([aid, bid, aq, bq]):
        return pd.DataFrame()

    left = a[[aid, aq]].copy()
    right = b[[bid, bq]].copy()

    left.columns = ["Component_ID", "EBOM_Qty"]
    right.columns = ["Component_ID", "MBOM_Qty"]

    left["EBOM_Qty"] = pd.to_numeric(
        left["EBOM_Qty"], errors="coerce"
    )

    right["MBOM_Qty"] = pd.to_numeric(
        right["MBOM_Qty"], errors="coerce"
    )

    left = left.groupby(
        "Component_ID", as_index=False
    )["EBOM_Qty"].sum()

    right = right.groupby(
        "Component_ID", as_index=False
    )["MBOM_Qty"].sum()

    result = left.merge(
        right, on="Component_ID", how="outer"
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


# ============================================================
# 2. INVENTORY RISK ANALYSIS
# ============================================================

def analyze_inventory(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    stock_col = find_column(result, STOCK_COLUMNS)
    reorder_col = find_column(result, REORDER_COLUMNS)

    if not stock_col:
        return pd.DataFrame()

    result["Available_Stock"] = pd.to_numeric(
        result[stock_col], errors="coerce"
    )

    # Use an explicit reorder/safety level if supplied.
    if reorder_col:

        result["Reorder_Level"] = pd.to_numeric(
            result[reorder_col], errors="coerce"
        )

    else:

        demand_col = find_column(
            result, REQUIRED_COLUMNS
        )

        if demand_col:

            result["Reorder_Level"] = pd.to_numeric(
                result[demand_col], errors="coerce"
            )

        else:

            return pd.DataFrame()

    result["Inventory_Risk"] = result.apply(
        lambda row:
            "Data Missing"
            if pd.isna(row["Available_Stock"])
            or pd.isna(row["Reorder_Level"])
            else "High"
            if row["Available_Stock"] < row["Reorder_Level"]
            else "Normal",
        axis=1
    )

    result["Inventory_Gap"] = (
        result["Reorder_Level"] -
        result["Available_Stock"]
    ).clip(lower=0)

    return result


# ============================================================
# 3. MRP ANALYSIS
# ============================================================

def analyze_mrp(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    required_col = find_column(
        result, REQUIRED_COLUMNS
    )

    available_col = find_column(
        result, AVAILABLE_COLUMNS
    )

    if not required_col or not available_col:
        return pd.DataFrame()

    result["Required_Qty"] = pd.to_numeric(
        result[required_col], errors="coerce"
    )

    result["Available_Qty"] = pd.to_numeric(
        result[available_col], errors="coerce"
    )

    result["Shortage_Qty"] = (
        result["Required_Qty"] -
        result["Available_Qty"]
    ).clip(lower=0)

    result["Material_Coverage_Percent"] = (
        result["Available_Qty"]
        .div(result["Required_Qty"].replace(0, float("nan")))
        * 100
    )

    result["MRP_Status"] = result.apply(
        lambda row:
            "Data Missing"
            if pd.isna(row["Required_Qty"])
            or pd.isna(row["Available_Qty"])
            else "Shortage"
            if row["Shortage_Qty"] > 0
            else "Covered",
        axis=1
    )

    return result


# ============================================================
# 4. PURCHASE ORDER RISK
# ============================================================

def analyze_purchase(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    due_col = find_column(
        result,
        [
            "Expected_Delivery_Date", "Due_Date",
            "Required_Date", "Delivery_Date",
            "Promised_Date", "Expected_Date"
        ]
    )

    actual_col = find_column(
        result,
        [
            "Actual_Delivery_Date", "Received_Date",
            "Actual_Date", "Goods_Receipt_Date"
        ]
    )

    if not due_col:
        return pd.DataFrame()

    today = pd.Timestamp(date.today())

    result["Expected_Delivery_Date"] = pd.to_datetime(
        result[due_col], errors="coerce"
    )

    if actual_col:

        result["Actual_Delivery_Date"] = pd.to_datetime(
            result[actual_col], errors="coerce"
        )

    else:

        result["Actual_Delivery_Date"] = pd.NaT

    result["Delivery_Risk"] = result.apply(
        lambda row:
            "Date Missing"
            if pd.isna(row["Expected_Delivery_Date"])
            else "Delayed"
            if pd.notna(row["Actual_Delivery_Date"])
            and row["Actual_Delivery_Date"] > row["Expected_Delivery_Date"]
            else "Overdue"
            if pd.isna(row["Actual_Delivery_Date"])
            and row["Expected_Delivery_Date"] < today
            else "On Track",
        axis=1
    )

    return result


# ============================================================
# 5. ECO IMPACT
# ============================================================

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

        result["ECO_Impact"] = result.apply(
            lambda row:
                "Change Detected"
                if str(row[old_col]) != str(row[new_col])
                else "No Revision Change",
            axis=1
        )

    else:

        result["ECO_Impact"] = "Review Required"

    return result


# ============================================================
# 6. SUPPLIER PERFORMANCE
# ============================================================

def analyze_supplier(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    col = find_column(
        result,
        [
            "On_Time_Delivery_Percentage",
            "On_Time_Rate",
            "OTD_Percentage",
            "Delivery_Performance",
            "On_Time_Percentage",
            "Delivery_Rate",
            "OTD"
        ]
    )

    if not col:
        result["Supplier_Risk"] = "Performance Data Missing"
        return result

    result["On_Time_Percentage"] = pd.to_numeric(
        result[col], errors="coerce"
    )

    result["Supplier_Risk"] = result[
        "On_Time_Percentage"
    ].apply(
        lambda x:
            "Data Missing" if pd.isna(x)
            else "High" if x < 70
            else "Medium" if x < 90
            else "Low"
    )

    return result


# ============================================================
# 7. PRODUCTION SCHEDULE RISK
# ============================================================

def analyze_production(df):

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    due_col = find_column(
        result, DUE_COLUMNS
    )

    actual_col = find_column(
        result, ACTUAL_DATE_COLUMNS
    )

    status_col = find_column(
        result,
        [
            "Status", "Production_Status",
            "Order_Status", "Work_Order_Status"
        ]
    )

    if not due_col:
        return pd.DataFrame()

    result["Planned_Completion_Date"] = pd.to_datetime(
        result[due_col], errors="coerce"
    )

    if actual_col:

        result["Actual_Completion_Date"] = pd.to_datetime(
            result[actual_col], errors="coerce"
        )

    else:

        result["Actual_Completion_Date"] = pd.NaT

    if status_col:

        completed = result[status_col].astype(str).str.lower().isin(
            ["completed", "closed", "complete", "finished"]
        )

    else:

        completed = pd.Series(False, index=result.index)

    today = pd.Timestamp(date.today())

    result["Production_Risk"] = "On Track"

    delayed = (
        result["Actual_Completion_Date"].notna()
        & result["Planned_Completion_Date"].notna()
        & (
            result["Actual_Completion_Date"]
            > result["Planned_Completion_Date"]
        )
    )

    overdue = (
        result["Actual_Completion_Date"].isna()
        & result["Planned_Completion_Date"].notna()
        & (result["Planned_Completion_Date"] < today)
        & ~completed
    )

    result.loc[delayed, "Production_Risk"] = "Delayed"
    result.loc[overdue, "Production_Risk"] = "Overdue"
    result.loc[completed, "Production_Risk"] = "Completed"

    result.loc[
        result["Planned_Completion_Date"].isna(),
        "Production_Risk"
    ] = "Date Missing"

    return result


# ============================================================
# METRIC AND CHART HELPERS
# ============================================================

def metric(items):

    cols = st.columns(len(items))

    for col, (label, value) in zip(cols, items):
        col.metric(label, value)


def show_table(df, title):

    st.subheader(title)

    if df.empty:
        st.warning(
            "No records detected. Check the sheet name and column headings."
        )
    else:
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )


def show_chart(df, column, title):

    if df.empty or column not in df.columns:
        st.warning(
            "Chart unavailable: matching data was not detected."
        )
        return

    counts = (
        df[column]
        .fillna("Data Missing")
        .astype(str)
        .value_counts()
        .reset_index()
    )

    counts.columns = ["Status", "Count"]

    color_map = {
        "High": RED,
        "Overdue": RED,
        "Delayed": RED,
        "Shortage": RED,
        "Mismatch": RED,
        "Medium": AMBER,
        "Normal": GREEN,
        "Low": GREEN,
        "On Track": GREEN,
        "Covered": GREEN,
        "Matched": GREEN,
        "Completed": BLUE,
        "Data Missing": "#78909C"
    }

    fig = px.bar(
        counts,
        x="Status",
        y="Count",
        color="Status",
        text="Count",
        title=title,
        color_discrete_map=color_map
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


# ============================================================
# HEADER AND NAVIGATION
# ============================================================

st.markdown("""
<div class="dashboard-header">
<h1>📊 PLM–ERP INTELLIGENCE DASHBOARD</h1>
<p>Engineering Change | Material Planning | Procurement | Production</p>
<p><b>Developed by TEJESHWNI KALEKAR</b></p>
</div>
""", unsafe_allow_html=True)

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


# ============================================================
# SESSION STATE
# ============================================================

for key in [
    "plm_sheets", "erp_sheets",
    "plm_bytes", "erp_bytes",
    "plm_filename", "erp_filename"
]:

    if key not in st.session_state:
        st.session_state[key] = None


# ============================================================
# UPLOAD PAGE
# ============================================================

if page == "Upload PLM & ERP Data":

    st.header("Upload PLM and ERP Workbooks")

    c1, c2 = st.columns(2)

    with c1:

        plm_file = st.file_uploader(
            "Upload PLM Excel Workbook",
            type=["xlsx", "xls"]
        )

    with c2:

        erp_file = st.file_uploader(
            "Upload ERP Excel Workbook",
            type=["xlsx", "xls"]
        )

    if st.button(
        "PROCESS PLM AND ERP DATA",
        type="primary",
        use_container_width=True
    ):

        if plm_file is None or erp_file is None:

            st.error("Upload both workbooks.")

        else:

            try:

                pb = plm_file.getvalue()
                eb = erp_file.getvalue()

                ps = read_workbook(pb)
                es = read_workbook(eb)

                st.session_state.plm_sheets = ps
                st.session_state.erp_sheets = es
                st.session_state.plm_bytes = pb
                st.session_state.erp_bytes = eb
                st.session_state.plm_filename = plm_file.name
                st.session_state.erp_filename = erp_file.name

                fingerprint = hashlib.sha256(
                    pb + eb
                ).hexdigest()

                data = prepare_data(ps, es)

                results = {
                    "BOM": analyze_bom(data),
                    "Inventory": analyze_inventory(data["Inventory"]),
                    "MRP": analyze_mrp(data["MRP"]),
                    "Purchase": analyze_purchase(data["Purchase"]),
                    "ECO": analyze_eco(data["ECO"]),
                    "Supplier": analyze_supplier(data["Supplier"]),
                    "Production": analyze_production(data["Production"])
                }

                metrics_data = {
                    "BOM Mismatches": int(
                        (results["BOM"].get(
                            "BOM_Status", pd.Series(dtype=str)
                        ) == "Mismatch").sum()
                    ),
                    "Inventory High Risk": int(
                        (results["Inventory"].get(
                            "Inventory_Risk", pd.Series(dtype=str)
                        ) == "High").sum()
                    ),
                    "MRP Shortages": int(
                        (results["MRP"].get(
                            "MRP_Status", pd.Series(dtype=str)
                        ) == "Shortage").sum()
                    ),
                    "PO Delivery Risks": int(
                        results["Purchase"].get(
                            "Delivery_Risk", pd.Series(dtype=str)
                        ).isin(["Delayed", "Overdue"]).sum()
                    ),
                    "Production Risks": int(
                        results["Production"].get(
                            "Production_Risk", pd.Series(dtype=str)
                        ).isin(["Delayed", "Overdue"]).sum()
                    )
                }

                tables_data = {
                    key: value.to_dict("records")
                    for key, value in results.items()
                }

                report_id = save_report(
                    plm_file.name,
                    erp_file.name,
                    fingerprint,
                    metrics_data,
                    tables_data,
                    pb,
                    eb
                )

                st.success(
                    f"Workbooks processed successfully. Report: {report_id}"
                )

                st.subheader("Detected Workbook Sheets")

                st.write("PLM sheets:", list(ps.keys()))
                st.write("ERP sheets:", list(es.keys()))

                st.subheader("Data Recognition Check")

                for key, df in data.items():

                    if df.empty:
                        st.error(f"{key}: Sheet not detected.")
                    else:
                        st.success(
                            f"{key}: {len(df)} records detected."
                        )
                        st.caption(
                            "Columns: " + ", ".join(map(str, df.columns))
                        )

            except Exception as e:

                st.error(f"Processing error: {e}")


# ============================================================
# LOAD DATA FROM CURRENT SESSION
# ============================================================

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
    purchase = analyze_purchase(data["Purchase"])
    eco = analyze_eco(data["ECO"])
    supplier = analyze_supplier(data["Supplier"])
    production = analyze_production(data["Production"])


# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================

if page == "Executive Dashboard":

    st.header("Executive Dashboard")

    if data is None:

        st.warning(
            "Upload and process PLM and ERP workbooks first."
        )

    else:

        st.caption(
            f"PLM: {st.session_state.plm_filename} | "
            f"ERP: {st.session_state.erp_filename}"
        )

        metric([
            ("BOM Mismatches",
             int((bom["BOM_Status"] == "Mismatch").sum())
             if not bom.empty else 0),

            ("Inventory High Risk",
             int((inventory["Inventory_Risk"] == "High").sum())
             if not inventory.empty else 0),

            ("MRP Shortages",
             int((mrp["MRP_Status"] == "Shortage").sum())
             if not mrp.empty else 0),

            ("PO Delays",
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

        st.subheader("Seven Intelligence Visualisations")

        c1, c2 = st.columns(2)

        with c1:
            show_chart(bom, "BOM_Status", "1. EBOM–MBOM Matching")

        with c2:
            show_chart(
                inventory, "Inventory_Risk", "2. Inventory Risk"
            )

        c3, c4 = st.columns(2)

        with c3:
            show_chart(mrp, "MRP_Status", "3. MRP Shortages")

        with c4:
            show_chart(
                purchase, "Delivery_Risk", "4. Purchase Delivery Risk"
            )

        c5, c6 = st.columns(2)

        with c5:
            show_chart(eco, "ECO_Impact", "5. ECO Impact")

        with c6:
            show_chart(
                supplier, "Supplier_Risk", "6. Supplier Performance"
            )

        show_chart(
            production,
            "Production_Risk",
            "7. Production Schedule Risk"
        )

        st.divider()
        st.subheader("Detailed Priority Tables")

        with st.expander("Inventory Details"):
            show_table(inventory, "Inventory")

        with st.expander("MRP Details"):
            show_table(mrp, "MRP")

        with st.expander("Production Details"):
            show_table(production, "Production")


# ============================================================
# INDIVIDUAL ANALYSIS PAGES
# ============================================================

elif page in [
    "BOM Comparison", "Inventory Risk", "MRP Analysis",
    "Purchase Order Risk", "ECO Impact",
    "Supplier Performance", "Production Risk"
]:

    if data is None:

        st.warning("Upload and process workbooks first.")

    elif page == "BOM Comparison":

        show_table(bom, "EBOM–MBOM Comparison")
        show_chart(bom, "BOM_Status", "BOM Status")

    elif page == "Inventory Risk":

        show_table(inventory, "Inventory Risk Details")
        show_chart(
            inventory, "Inventory_Risk", "Inventory Risk"
        )

    elif page == "MRP Analysis":

        show_table(mrp, "MRP Material Requirements")

        if not mrp.empty:

            metric([
                ("Total Shortage",
                 round(mrp["Shortage_Qty"].sum(), 2)),
                ("Shortage Records",
                 int((mrp["MRP_Status"] == "Shortage").sum())),
                ("Covered Records",
                 int((mrp["MRP_Status"] == "Covered").sum()))
            ])

            show_chart(mrp, "MRP_Status", "MRP Status")

    elif page == "Purchase Order Risk":

        show_table(purchase, "Purchase Orders")
        show_chart(
            purchase, "Delivery_Risk", "Delivery Risk"
        )

    elif page == "ECO Impact":

        show_table(eco, "Engineering Change Records")
        show_chart(eco, "ECO_Impact", "ECO Impact")

    elif page == "Supplier Performance":

        show_table(supplier, "Supplier Records")
        show_chart(
            supplier, "Supplier_Risk", "Supplier Risk"
        )

    elif page == "Production Risk":

        show_table(production, "Production Schedule")
        show_chart(
            production, "Production_Risk", "Production Risk"
        )


# ============================================================
# DATA EXPLORER
# ============================================================

elif page == "Data Explorer":

    st.header("Data Explorer")

    if data is None:

        st.warning("Upload workbooks first.")

    else:

        source = st.selectbox(
            "Select data sheet",
            list(data.keys())
        )

        df = data[source]

        show_table(df, source)

        if not df.empty:

            st.download_button(
                "Download CSV",
                data=df.to_csv(index=False).encode("utf-8"),
                file_name=f"{source}.csv",
                mime="text/csv"
            )


# ============================================================
# SAVED REPORTS AND HISTORY
# ============================================================

elif page == "Saved Reports & History":

    st.header("Saved Reports & History")

    try:

        reports = get_reports()

        if not reports:

            st.info("No saved reports available.")

        else:

            report_df = pd.DataFrame(
                reports,
                columns=[
                    "Report ID", "Created At",
                    "PLM Workbook", "ERP Workbook"
                ]
            )

            st.dataframe(
                report_df,
                use_container_width=True,
                hide_index=True
            )

            selected_id = st.selectbox(
                "Select report",
                [r[0] for r in reports]
            )

            row = load_report(selected_id)

            if row:

                st.write("Created:", row[1])
                st.write("PLM file:", row[2])
                st.write("ERP file:", row[3])

                try:

                    saved_metrics = json.loads(row[4] or "{}")
                    saved_tables = json.loads(row[5] or "{}")

                    st.subheader("Saved KPIs")

                    metric(list(saved_metrics.items()))

                    st.subheader("Saved Tables")

                    for name, records in saved_tables.items():

                        with st.expander(name):

                            st.dataframe(
                                pd.DataFrame(records),
                                use_container_width=True
                            )

                except Exception as e:

                    st.error(f"Could not read report: {e}")

                c1, c2 = st.columns(2)

                with c1:

                    if row[6]:

                        st.download_button(
                            "Download PLM Workbook",
                            data=row[6],
                            file_name=row[2]
                        )

                with c2:

                    if row[7]:

                        st.download_button(
                            "Download ERP Workbook",
                            data=row[7],
                            file_name=row[3]
                        )

                if st.checkbox("Confirm report deletion"):

                    if st.button("Delete Report"):

                        delete_report(selected_id)
                        st.success("Report deleted.")
                        st.rerun()

    except Exception as e:

        st.error(f"Report history error: {e}")


# ============================================================
# FOOTER
# ============================================================

st.markdown("""
<div class="footer">
PLM–ERP Intelligence Dashboard |
Developed by TEJESHWNI KALEKAR
</div>
""", unsafe_allow_html=True)
