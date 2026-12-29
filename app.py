# ============================================================
# PLM-ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWINI KALEKAR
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
# DOWNLOAD ATTRIBUTION
# ============================================================
AUTHOR_NAME = "TEJESHWINI KALEKAR"
AUTHOR_FILE_PREFIX = "TEJESHWINI_KALEKAR"

def branded_filename(filename):
    """Add dashboard developer attribution to every exported filename."""
    base = os.path.basename(str(filename or "download"))
    if not base.startswith(AUTHOR_FILE_PREFIX):
        base = f"{AUTHOR_FILE_PREFIX}_{base}"
    return base

def add_excel_attribution(file_bytes):
    """Embed developer attribution in an .xlsx workbook without changing its data sheets."""
    try:
        from openpyxl import load_workbook
        source = io.BytesIO(file_bytes.getvalue() if hasattr(file_bytes, "getvalue") else file_bytes)
        workbook = load_workbook(source)
        workbook.properties.creator = AUTHOR_NAME
        workbook.properties.lastModifiedBy = AUTHOR_NAME
        workbook.properties.description = (
            "PLM-ERP Intelligence Dashboard export. Dashboard developed by " + AUTHOR_NAME + "."
        )
        sheet_name = "Dashboard Attribution"
        if sheet_name in workbook.sheetnames:
            del workbook[sheet_name]
        sheet = workbook.create_sheet(sheet_name)
        sheet["A1"] = "PLM–ERP INTELLIGENCE DASHBOARD"
        sheet["A2"] = "Developed by"
        sheet["B2"] = AUTHOR_NAME
        sheet["A3"] = "Attribution"
        sheet["B3"] = "Dashboard design, analysis workflow and export generated using the dashboard developed by TEJESHWINI KALEKAR."
        sheet["A4"] = "Generated on"
        sheet["B4"] = datetime.now().strftime("%d %b %Y, %H:%M:%S")
        sheet.column_dimensions["A"].width = 24
        sheet.column_dimensions["B"].width = 105
        from openpyxl.styles import Font, PatternFill, Alignment
        for cell in sheet[1]:
            cell.font = Font(bold=True, color="FFFFFF", size=14)
            cell.fill = PatternFill("solid", fgColor="1B5E3B")
        for row in range(2, 5):
            sheet.cell(row=row, column=1).font = Font(bold=True, color="1B5E3B")
            sheet.cell(row=row, column=2).alignment = Alignment(wrap_text=True, vertical="top")
        output = io.BytesIO()
        workbook.save(output)
        return output.getvalue()
    except Exception:
        # Keep legacy .xls or unreadable workbook downloads available; filename remains branded.
        return file_bytes.getvalue() if hasattr(file_bytes, "getvalue") else file_bytes

# ============================================================
# PAGE CONFIGURATION
# ============================================================
st.set_page_config(page_title="PLM-ERP Intelligence Dashboard", page_icon="📊", layout="wide")
RED = "#B71C1C"
AMBER = "#F9A825"
GREEN = "#1B5E20"
BLUE = "#1565C0"
DARK = "#263238"
DB_PATH = os.environ.get("DB_PATH", "plm_erp_reports.db")
PRODUCT_ID = "GBX-001"

st.markdown("""
<style>
/* LIGHT GREEN PAGE BACKGROUND */
.stApp {
    background: linear-gradient(180deg, #F4FAF5 0%, #EDF5EF 100%);
}

/* MAIN CONTENT SPACING */
.block-container {
    padding-top: 1.3rem;
    padding-bottom: 2rem;
    max-width: 1500px;
}

/* FOREST GREEN DASHBOARD HEADER */
.dashboard-header {
    background: linear-gradient(110deg, #123D2A 0%, #1B5E3B 55%, #388E5B 100%);
    padding: 28px 32px;
    border-radius: 18px;
    color: white;
    margin-bottom: 22px;
    box-shadow: 0 8px 24px rgba(27, 94, 59, 0.16);
}

.dashboard-header h1 {
    color: white;
    font-size: 2rem;
    letter-spacing: 0.4px;
    margin-bottom: 6px;
}

.dashboard-header p {
    color: #E5F3E9;
    margin: 3px 0;
}

/* WHITE KPI / METRIC CARDS */
div[data-testid="stMetric"] {
    background: white;
    border: 1px solid #D9E9DD;
    border-left: 5px solid #2E7D4F;
    padding: 15px 16px;
    border-radius: 13px;
    box-shadow: 0 3px 12px rgba(27, 94, 59, 0.06);
}

/* LIGHT GREEN SIDEBAR AND CLEAR NAVIGATION */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #E6F1E8 0%, #F1F7F2 100%);
    border-right: 1px solid #D2E4D6;
}

section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] span {
    color: #17452D;
}

section[data-testid="stSidebar"] [data-testid="stRadio"] > label {
    color: #17452D;
    font-weight: 700;
    letter-spacing: 0.3px;
}

section[data-testid="stSidebar"] [role="radiogroup"] label {
    padding: 7px 9px;
    border-radius: 8px;
    margin: 2px 0;
}

section[data-testid="stSidebar"] [role="radiogroup"] label:hover {
    background: #D7EADB;
}

/* GREEN BUTTONS */
.stButton > button,
.stDownloadButton > button {
    background: #267447;
    color: white;
    border: 1px solid #267447;
    border-radius: 9px;
    font-weight: 600;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: #185B35;
    color: white;
    border-color: #185B35;
}

/* INPUT FIELDS */
.stTextInput input,
.stNumberInput input,
.stSelectbox div[data-baseweb="select"] {
    border-radius: 8px;
}

/* SECTION CONTAINERS */
[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 14px;
    border-color: #D9E9DD;
}

/* HEADINGS */
h1, h2, h3 {
    color: #17452D;
}

/* REPORT AND SECTION POLISH */
[data-testid="stExpander"] {
    border: 1px solid #D9E9DD;
    border-radius: 11px;
    background: rgba(255, 255, 255, 0.72);
}

[data-testid="stDataFrame"] {
    border: 1px solid #D9E9DD;
    border-radius: 10px;
    overflow: hidden;
}

.stCaption {
    color: #52745D;
}

/* FOOTER */
.footer {
    text-align: center;
    color: #52745D;
    padding: 24px 10px;
    font-size: 12px;
    border-top: 1px solid #D9E9DD;
    margin-top: 28px;
}

/* STATUS PILL STRUCTURE PRESERVED */
.status-pill {
    display: inline-block;
    padding: 5px 10px;
    border-radius: 20px;
    font-weight: 700;
    font-size: 12px;
    margin: 2px;
}

/* COMPACT EXECUTIVE DASHBOARD CHART CARDS */
div[data-testid="stPlotlyChart"] {
    background: #FFFFFF;
    border: 1px solid #D9E9DD;
    border-radius: 10px;
    padding: 3px;
    margin-bottom: 4px;
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# DATABASE / SAVED REPORTS
# ============================================================
def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""CREATE TABLE IF NOT EXISTS reports (
        report_id TEXT PRIMARY KEY, created_at TEXT, plm_filename TEXT,
        erp_filename TEXT, fingerprint TEXT, metrics_json TEXT,
        tables_json TEXT, plm_file BLOB, erp_file BLOB)""")
    existing = {r[1] for r in conn.execute("PRAGMA table_info(reports)").fetchall()}
    required = {"report_id":"TEXT", "created_at":"TEXT", "plm_filename":"TEXT",
                "erp_filename":"TEXT", "fingerprint":"TEXT", "metrics_json":"TEXT",
                "tables_json":"TEXT", "plm_file":"BLOB", "erp_file":"BLOB"}
    for name, dtype in required.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE reports ADD COLUMN {name} {dtype}")
    if "metrics" in existing:
        conn.execute("UPDATE reports SET metrics_json=metrics WHERE metrics_json IS NULL")
    conn.commit()
    return conn


def save_report(plm_name, erp_name, fingerprint, metrics, tables, plm_bytes, erp_bytes):
    conn = get_connection()
    report_id = "RPT-" + fingerprint[:12]
    values = (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), plm_name, erp_name,
              json.dumps(metrics, default=str), json.dumps(tables, default=str), plm_bytes, erp_bytes)
    exists = conn.execute("SELECT report_id FROM reports WHERE fingerprint=?", (fingerprint,)).fetchone()
    if exists:
        conn.execute("""UPDATE reports SET created_at=?,plm_filename=?,erp_filename=?,
            metrics_json=?,tables_json=?,plm_file=?,erp_file=? WHERE fingerprint=?""", values + (fingerprint,))
    else:
        conn.execute("""INSERT INTO reports (report_id,created_at,plm_filename,erp_filename,
            fingerprint,metrics_json,tables_json,plm_file,erp_file) VALUES (?,?,?,?,?,?,?,?,?)""",
            (report_id, values[0], values[1], values[2], fingerprint, values[3], values[4], values[5], values[6]))
    conn.commit(); conn.close()
    return report_id


def get_reports():
    conn = get_connection()
    rows = conn.execute("SELECT report_id,created_at,plm_filename,erp_filename FROM reports ORDER BY created_at DESC").fetchall()
    conn.close()
    return rows


def load_report(report_id):
    conn = get_connection()
    row = conn.execute("SELECT report_id,created_at,plm_filename,erp_filename,metrics_json,tables_json,plm_file,erp_file FROM reports WHERE report_id=?", (report_id,)).fetchone()
    conn.close()
    return row


def delete_report(report_id):
    conn = get_connection(); conn.execute("DELETE FROM reports WHERE report_id=?", (report_id,)); conn.commit(); conn.close()


def build_all_tables_excel(tables):
    """Create one Excel worksheet containing all saved report tables vertically."""
    output = io.BytesIO()
    preferred_order = ["BOM", "Inventory", "MRP", "Purchase", "ECO", "Supplier", "Production"]
    ordered_names = [name for name in preferred_order if name in tables]
    ordered_names.extend(name for name in tables if name not in ordered_names)

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        sheet_name = "All Saved Tables"
        workbook = writer.book
        worksheet = workbook.create_sheet(sheet_name)
        if "Sheet" in workbook.sheetnames:
            del workbook["Sheet"]

        from openpyxl.styles import Font, PatternFill, Border, Side, Alignment

        dark_green = "1B5E3B"
        pale_green = "E6F1E8"
        white = "FFFFFF"
        thin_green = Side(style="thin", color="D9E9DD")

        worksheet.cell(row=1, column=1, value="PLM–ERP Intelligence Dashboard | Saved Report Tables")
        worksheet.cell(row=1, column=1).font = Font(bold=True, size=16, color=white)
        worksheet.cell(row=1, column=1).fill = PatternFill("solid", fgColor=dark_green)
        worksheet.merge_cells(start_row=1, start_column=1, end_row=1, end_column=6)
        worksheet.row_dimensions[1].height = 28

        worksheet.cell(row=2, column=1, value=f"Workbook generated: {datetime.now().strftime('%d %b %Y, %H:%M:%S')}")
        worksheet.cell(row=2, column=1).font = Font(italic=True, size=10, color="52745D")
        worksheet.merge_cells(start_row=2, start_column=1, end_row=2, end_column=6)

        current_row = 4
        for name in ordered_names:
            records = tables.get(name, [])
            frame = pd.DataFrame(records if records is not None else [])

            heading = worksheet.cell(row=current_row, column=1, value=str(name))
            heading.font = Font(bold=True, size=12, color=white)
            heading.fill = PatternFill("solid", fgColor=dark_green)
            heading.alignment = Alignment(vertical="center")
            worksheet.merge_cells(start_row=current_row, start_column=1,
                                  end_row=current_row, end_column=max(1, len(frame.columns)))
            worksheet.row_dimensions[current_row].height = 22
            current_row += 1

            if frame.empty and len(frame.columns) == 0:
                worksheet.cell(row=current_row, column=1, value="No records available")
                current_row += 2
                continue

            frame.to_excel(writer, sheet_name=sheet_name, startrow=current_row - 1, index=False)
            header_row = current_row
            for cell in worksheet[header_row]:
                cell.font = Font(bold=True, color=dark_green)
                cell.fill = PatternFill("solid", fgColor=pale_green)
                cell.border = Border(bottom=thin_green)
                cell.alignment = Alignment(vertical="center", wrap_text=True)

            for row_cells in worksheet.iter_rows(min_row=header_row + 1,
                                                  max_row=header_row + len(frame),
                                                  max_col=len(frame.columns)):
                for cell in row_cells:
                    cell.border = Border(bottom=thin_green)
                    cell.alignment = Alignment(vertical="top", wrap_text=True)

            for column_cells in worksheet.iter_cols(min_col=1, max_col=len(frame.columns),
                                                     min_row=header_row,
                                                     max_row=header_row + len(frame)):
                column_letter = column_cells[0].column_letter
                max_length = max((len(str(cell.value)) if cell.value is not None else 0)
                                 for cell in column_cells)
                worksheet.column_dimensions[column_letter].width = min(max(max_length + 2, 12), 42)

            current_row = header_row + len(frame) + 3

        worksheet.freeze_panes = "A4"
        worksheet.sheet_view.showGridLines = False
        worksheet.sheet_properties.pageSetUpPr.fitToPage = True
        worksheet.page_setup.fitToWidth = 1
        worksheet.page_setup.fitToHeight = 0
        worksheet.sheet_properties.outlinePr.summaryBelow = True

    output.seek(0)
    return output.getvalue()

# ============================================================
# WORKBOOK / COLUMN DETECTION
# ============================================================
def clean_name(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def find_column(df, aliases):
    if df is None or df.empty:
        return None
    lookup = {clean_name(c): c for c in df.columns}
    for alias in aliases:
        if clean_name(alias) in lookup:
            return lookup[clean_name(alias)]
    return None


def read_workbook(file_bytes):
    xls = pd.ExcelFile(io.BytesIO(file_bytes))
    sheets = {}
    for name in xls.sheet_names:
        df = pd.read_excel(io.BytesIO(file_bytes), sheet_name=name)
        df.columns = [str(c).strip() for c in df.columns]
        sheets[name] = df.dropna(how="all")
    return sheets


def get_sheet(sheets, exact_name):
    """Use an exact sheet name to avoid accidentally selecting Summary/other sheets."""
    for name, df in sheets.items():
        if clean_name(name) == clean_name(exact_name):
            return df.copy()
    return pd.DataFrame()


def first_column(df, aliases):
    return find_column(df, aliases)

# Actual column names in the supplied workbooks, plus common export aliases.
ID_ALIASES = ["Component_ID", "Item_ID", "Part_Number", "Material_ID", "Item_Code", "Component", "Product_Code", "Item", "Child Part Number", "Affected Component", "item_code"]
QTY_ALIASES = ["Quantity", "Qty", "BOM_Qty", "Component_Qty", "Required_Qty", "Required_Quantity", "Item_Qty", "qty"]


def prepare_data(plm_sheets, erp_sheets):
    return {
        "EBOM": get_sheet(plm_sheets, "EBOM"),
        "MBOM": get_sheet(erp_sheets, "BOM_Items"),
        "Inventory": get_sheet(erp_sheets, "Inventory"),
        "MRP": get_sheet(erp_sheets, "MRP"),
        "Purchase": get_sheet(erp_sheets, "Purchase_Orders"),
        "Supplier": get_sheet(erp_sheets, "Supplier_Performance"),
        "Production": get_sheet(erp_sheets, "Work_Orders"),
        "ECO": get_sheet(plm_sheets, "ECO_Impact")
    }

# ============================================================
# 1. EBOM - MBOM COMPARISON
# ============================================================
def analyze_bom(data, erp_sheets=None):
    ebom = data["EBOM"].copy()
    mbom = data["MBOM"].copy()
    if ebom.empty or mbom.empty:
        return pd.DataFrame()

    parent_col = find_column(ebom, ["Parent Part Number"])
    child_col = find_column(ebom, ["Child Part Number", "Component_ID", "Part_Number"])
    rev_col = find_column(ebom, ["Revision"])
    eq_col = find_column(ebom, QTY_ALIASES)
    item_col = find_column(mbom, ["item_code", "Component_ID", "Item_Code"])
    mq_col = find_column(mbom, ["qty", "Quantity", "BOM_Qty"])
    product_col = find_column(mbom, ["product_id"])
    if not all([child_col, eq_col, item_col, mq_col]):
        return pd.DataFrame()

    # Restrict the engineering BOM to GBX-001 and the released/current Rev B.
    if parent_col:
        ebom = ebom[ebom[parent_col].astype(str).str.strip() == PRODUCT_ID].copy()
    if rev_col and (ebom[rev_col].astype(str).str.strip() == "Rev B").any():
        ebom = ebom[ebom[rev_col].astype(str).str.strip() == "Rev B"].copy()
    if product_col:
        mbom = mbom[mbom[product_col].astype(str).str.strip() == PRODUCT_ID].copy()

    # Select the ERPNext default active BOM, not all historical BOM versions.
    if erp_sheets is not None:
        bom_headers = get_sheet(erp_sheets, "BOM")
        if not bom_headers.empty:
            name_col = find_column(bom_headers, ["name"])
            active_col = find_column(bom_headers, ["is_active"])
            default_col = find_column(bom_headers, ["is_default"])
            header_item_col = find_column(bom_headers, ["item"])
            if name_col:
                headers = bom_headers.copy()
                if header_item_col:
                    headers = headers[headers[header_item_col].astype(str).str.strip() == PRODUCT_ID]
                if active_col:
                    headers = headers[pd.to_numeric(headers[active_col], errors="coerce").fillna(0) == 1]
                if default_col and (pd.to_numeric(headers[default_col], errors="coerce") == 1).any():
                    headers = headers[pd.to_numeric(headers[default_col], errors="coerce") == 1]
                valid_parents = headers[name_col].astype(str).tolist()
                parent_bom_col = find_column(mbom, ["parent"])
                if valid_parents and parent_bom_col:
                    mbom = mbom[mbom[parent_bom_col].astype(str).isin(valid_parents)].copy()

    left = ebom[[child_col, eq_col]].copy(); right = mbom[[item_col, mq_col]].copy()
    left.columns = ["Component_ID", "EBOM_Qty"]; right.columns = ["Component_ID", "MBOM_Qty"]
    left["Component_ID"] = left["Component_ID"].astype(str).str.strip()
    right["Component_ID"] = right["Component_ID"].astype(str).str.strip()
    left["EBOM_Qty"] = pd.to_numeric(left["EBOM_Qty"], errors="coerce")
    right["MBOM_Qty"] = pd.to_numeric(right["MBOM_Qty"], errors="coerce")
    # Multiple repeated PLM rows are revision export repetitions; mean gives per-unit quantity.
    left = left.groupby("Component_ID", as_index=False)["EBOM_Qty"].mean()
    right = right.groupby("Component_ID", as_index=False)["MBOM_Qty"].mean()
    result = left.merge(right, on="Component_ID", how="outer")
    result["EBOM_Qty"] = result["EBOM_Qty"].fillna(0)
    result["MBOM_Qty"] = result["MBOM_Qty"].fillna(0)
    result["Quantity_Difference"] = result["MBOM_Qty"] - result["EBOM_Qty"]
    result["BOM_Status"] = result["Quantity_Difference"].round(6).apply(lambda x: "Matched" if x == 0 else "Mismatch")
    return result.sort_values("Component_ID").reset_index(drop=True)

# ============================================================
# 2. INVENTORY RISK
# ============================================================
def analyze_inventory(df):
    if df.empty:
        return pd.DataFrame()
    result = df.copy()
    item_col = find_column(result, ["item_code", "Item_Code", "Component_ID"])
    actual_col = find_column(result, ["actual_qty", "Available_Stock", "Stock_Qty"])
    reserved_col = find_column(result, ["reserved_qty", "Reserved_Qty"])
    ordered_col = find_column(result, ["ordered_qty", "Ordered_Qty"])
    projected_col = find_column(result, ["projected_qty", "Projected_Qty"])
    if not actual_col and not projected_col:
        return pd.DataFrame()
    result["Actual_Stock"] = pd.to_numeric(result[actual_col], errors="coerce") if actual_col else float("nan")
    result["Reserved_Stock"] = pd.to_numeric(result[reserved_col], errors="coerce") if reserved_col else 0
    result["Ordered_Stock"] = pd.to_numeric(result[ordered_col], errors="coerce") if ordered_col else 0
    result["Projected_Stock"] = pd.to_numeric(result[projected_col], errors="coerce") if projected_col else result["Actual_Stock"] - result["Reserved_Stock"] + result["Ordered_Stock"]
    # The supplied ERPNext export has no reorder/safety-stock field. Do not invent one.
    result["Inventory_Risk"] = result["Projected_Stock"].apply(
        lambda x: "Data Missing" if pd.isna(x) else ("Stockout Risk" if x <= 0 else "Positive Stock")
    )
    result["Inventory_Gap"] = (-result["Projected_Stock"]).clip(lower=0)
    return result

# ============================================================
# 3. MRP ANALYSIS
# ============================================================
def analyze_mrp(df):
    if df.empty:
        return pd.DataFrame()
    result = df.copy()
    req = find_column(result, ["required_qty", "Required_Qty", "Required_Quantity"])
    avail = find_column(result, ["available_qty", "Available_Qty", "Available_Stock"])
    short = find_column(result, ["shortage_qty", "Shortage_Qty"])
    if not req or not avail:
        return pd.DataFrame()
    result["Required_Qty"] = pd.to_numeric(result[req], errors="coerce")
    result["Available_Qty"] = pd.to_numeric(result[avail], errors="coerce")
    calculated = (result["Required_Qty"] - result["Available_Qty"]).clip(lower=0)
    result["Shortage_Qty"] = pd.to_numeric(result[short], errors="coerce").fillna(calculated) if short else calculated
    result["Material_Coverage_Percent"] = result["Available_Qty"].div(result["Required_Qty"].replace(0, float("nan"))) * 100
    status_col = find_column(result, ["status", "MRP_Status"])
    if status_col:
        status = result[status_col].astype(str).str.lower()
        result["MRP_Status"] = result["Shortage_Qty"].apply(lambda x: "Data Missing" if pd.isna(x) else ("Shortage" if x > 0 else "Covered"))
        result.loc[status.str.contains("critical", na=False), "MRP_Status"] = "Critical Shortage"
    else:
        result["MRP_Status"] = result["Shortage_Qty"].apply(lambda x: "Data Missing" if pd.isna(x) else ("Shortage" if x > 0 else "Covered"))
    return result

# ============================================================
# 4. PURCHASE ORDER RISK
# ============================================================
def analyze_purchase(df):
    if df.empty:
        return pd.DataFrame()
    result = df.copy()
    due = find_column(result, ["schedule_date", "expected_delivery_date", "due_date", "required_date", "delivery_date"])
    actual = find_column(result, ["actual_delivery_date", "received_date", "actual_date"])
    status_col = find_column(result, ["status", "PO_Status"])
    if not due:
        return pd.DataFrame()
    result["Expected_Delivery_Date"] = pd.to_datetime(result[due], errors="coerce")
    result["Actual_Delivery_Date"] = pd.to_datetime(result[actual], errors="coerce") if actual else pd.NaT
    if status_col:
        status = result[status_col].astype(str).str.lower()
        result["Delivery_Risk"] = "On Track"
        result.loc[status.str.contains("critical delay", na=False), "Delivery_Risk"] = "Critical Delay"
        result.loc[status.str.contains("delayed", na=False), "Delivery_Risk"] = "Delayed"
        result.loc[status.str.contains("completed", na=False), "Delivery_Risk"] = "Completed"
        result.loc[status.str.contains("to receive", na=False), "Delivery_Risk"] = "Open"
        result.loc[result["Expected_Delivery_Date"].isna(), "Delivery_Risk"] = "Date Missing"
    else:
        today = pd.Timestamp(date.today())
        late = result["Actual_Delivery_Date"].notna() & result["Expected_Delivery_Date"].notna() & (result["Actual_Delivery_Date"] > result["Expected_Delivery_Date"])
        overdue = result["Actual_Delivery_Date"].isna() & result["Expected_Delivery_Date"].notna() & (result["Expected_Delivery_Date"] < today)
        result["Delivery_Risk"] = "On Track"
        result.loc[late, "Delivery_Risk"] = "Delayed"
        result.loc[overdue, "Delivery_Risk"] = "Overdue"
        result.loc[result["Expected_Delivery_Date"].isna(), "Delivery_Risk"] = "Date Missing"
    return result

# ============================================================
# 5. ECO IMPACT
# ============================================================
def analyze_eco(df):
    if df.empty:
        return pd.DataFrame()
    result = df.copy()
    old_col = find_column(result, ["Old Quantity", "Old_Quantity"])
    new_col = find_column(result, ["New Quantity", "New_Quantity"])
    delta_col = find_column(result, ["Quantity Delta", "Quantity_Delta"])
    cost_col = find_column(result, ["Est Cost Impact", "Est_Cost_Impact", "Estimated_Cost_Impact"])
    if old_col and new_col:
        result["Old_Quantity_Value"] = pd.to_numeric(result[old_col], errors="coerce")
        result["New_Quantity_Value"] = pd.to_numeric(result[new_col], errors="coerce")
        result["Quantity_Change"] = pd.to_numeric(result[delta_col], errors="coerce") if delta_col else result["New_Quantity_Value"] - result["Old_Quantity_Value"]
        result["ECO_Impact"] = result["Quantity_Change"].apply(lambda x: "Change Detected" if pd.notna(x) and x != 0 else ("No Quantity Change" if pd.notna(x) else "Data Missing"))
    else:
        result["ECO_Impact"] = "Review Required"
    if cost_col:
        result["Estimated_Cost_Impact"] = pd.to_numeric(result[cost_col], errors="coerce")
    return result

# ============================================================
# 6. SUPPLIER PERFORMANCE
# ============================================================
def analyze_supplier(df):
    if df.empty:
        return pd.DataFrame()
    result = df.copy()
    col = find_column(result, ["on_time_delivery_rate", "on_time_delivery_percentage", "on_time_rate", "otd_percentage", "delivery_rate"])
    if not col:
        result["Supplier_Risk"] = "Performance Data Missing"
        return result
    values = pd.to_numeric(result[col], errors="coerce")
    if not values.dropna().empty and values.dropna().between(0, 1).all():
        values = values * 100
    result["On_Time_Percentage"] = values
    result["Supplier_Risk"] = values.apply(lambda x: "Data Missing" if pd.isna(x) else ("High Risk" if x < 70 else ("Medium Risk" if x < 90 else "Low Risk")))
    return result

# ============================================================
# 7. PRODUCTION SCHEDULE RISK
# ============================================================
def analyze_production(df):
    if df.empty:
        return pd.DataFrame()
    result = df.copy()
    due = find_column(result, ["planned_end_date", "planned_completion_date", "due_date", "scheduled_date"])
    status_col = find_column(result, ["status", "production_status", "work_order_status"])
    if not due:
        return pd.DataFrame()
    result["Planned_Completion_Date"] = pd.to_datetime(result[due], errors="coerce")
    status = result[status_col].astype(str).str.lower() if status_col else pd.Series("", index=result.index)
    result["Production_Risk"] = "On Track"
    result.loc[status.str.contains("delayed", na=False), "Production_Risk"] = "Delayed"
    result.loc[status.str.contains("shortage", na=False), "Production_Risk"] = "Material Shortage"
    result.loc[status.str.contains("completed", na=False), "Production_Risk"] = "Completed"
    result.loc[status.str.contains("not started", na=False), "Production_Risk"] = "Not Started"
    result.loc[result["Planned_Completion_Date"].isna(), "Production_Risk"] = "Date Missing"
    return result

# ============================================================
# DISPLAY HELPERS
# ============================================================
def metric(items):
    cols = st.columns(max(1, len(items)))
    for col, (label, value) in zip(cols, items):
        col.metric(label, value)


def _cell_status_style(value):
    text = str(value).strip().lower()
    if any(word in text for word in ["critical", "high risk", "stockout", "shortage", "mismatch", "delayed", "overdue", "high priority"]):
        return "background-color:#FDE8E7;color:#A31313;font-weight:700;"
    if any(word in text for word in ["medium risk", "medium priority", "not started", "open", "review required", "change detected"]):
        return "background-color:#FFF3D6;color:#8A5300;font-weight:700;"
    if any(word in text for word in ["matched", "covered", "positive stock", "on track", "completed", "low risk", "no quantity change", "low priority", "normal", "healthy"]):
        return "background-color:#E4F5E9;color:#176B35;font-weight:700;"
    if any(word in text for word in ["data missing", "unknown", "not available"]):
        return "background-color:#EDF1F5;color:#526170;"
    return ""


def show_table(df, title):
    st.subheader(title)
    if df is None or df.empty:
        st.warning("No records detected for this analysis. Check the source sheet and required columns.")
    else:
        styled = df.style.map(_cell_status_style)
        st.dataframe(styled, width="stretch", hide_index=True)


def show_chart(df, column, title, height=230):
    """Render a compact status chart while preserving the dashboard colour mapping."""
    if df is None or df.empty or column not in df.columns:
        st.info(f"{title}: chart unavailable because matching data was not detected.")
        return

    counts = df[column].fillna("Data Missing").astype(str).value_counts().reset_index()
    counts.columns = ["Status", "Count"]
    color_map = {
        "High": RED, "High Risk": RED, "Critical Delay": RED, "Critical Shortage": RED,
        "Delayed": RED, "Overdue": RED, "Shortage": RED, "Mismatch": RED,
        "Stockout Risk": RED, "Material Shortage": RED,
        "Medium": AMBER, "Medium Risk": AMBER, "Normal": GREEN,
        "Low": GREEN, "Low Risk": GREEN, "Positive Stock": GREEN,
        "On Track": GREEN, "Covered": GREEN, "Matched": GREEN,
        "Completed": BLUE, "Not Started": AMBER, "Open": AMBER,
        "Change Detected": AMBER, "No Quantity Change": GREEN,
        "Data Missing": "#78909C"
    }
    fig = px.bar(
        counts, x="Status", y="Count", color="Status", text="Count",
        title=title, color_discrete_map=color_map
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=42, b=8),
        plot_bgcolor="white", paper_bgcolor="white", font_color=DARK,
        font=dict(size=10), title=dict(font=dict(size=13)),
        showlegend=False,
        xaxis=dict(title=None, tickfont=dict(size=9)),
        yaxis=dict(title=None, tickfont=dict(size=9), automargin=True)
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def build_results(data, erp_sheets):
    return {
        "BOM": analyze_bom(data, erp_sheets),
        "Inventory": analyze_inventory(data["Inventory"]),
        "MRP": analyze_mrp(data["MRP"]),
        "Purchase": analyze_purchase(data["Purchase"]),
        "ECO": analyze_eco(data["ECO"]),
        "Supplier": analyze_supplier(data["Supplier"]),
        "Production": analyze_production(data["Production"])
    }

# ============================================================
# HEADER / NAVIGATION
# ============================================================
st.markdown("""
<div class="dashboard-header">
<h1>📊 PLM–ERP INTELLIGENCE DASHBOARD</h1>
<p>Engineering Change | Material Planning | Procurement | Production</p>
<p><b>Developed by TEJESHWINI KALEKAR</b></p>
</div>
""", unsafe_allow_html=True)

page = st.sidebar.radio("NAVIGATION", [
    "Executive Dashboard", "Upload PLM & ERP Data", "BOM Comparison",
    "Inventory Risk", "MRP Analysis", "Purchase Order Risk", "ECO Impact",
    "Supplier Performance", "Production Risk", "Data Explorer", "Saved Reports & History"
])

# ============================================================
# SESSION STATE
# ============================================================
for key in ["plm_sheets", "erp_sheets", "plm_bytes", "erp_bytes", "plm_filename", "erp_filename"]:
    if key not in st.session_state:
        st.session_state[key] = None

# ============================================================
# UPLOAD PAGE
# ============================================================
if page == "Upload PLM & ERP Data":
    st.header("Upload PLM and ERP Workbooks")
    st.caption("Upload the consolidated Excel export from each system. Each workbook may contain multiple sheets.")
    c1, c2 = st.columns(2)
    with c1:
        plm_file = st.file_uploader("Upload PLM Excel Workbook", type=["xlsx", "xls"], key="plm_upload")
    with c2:
        erp_file = st.file_uploader("Upload ERP Excel Workbook", type=["xlsx", "xls"], key="erp_upload")

    if st.button("PROCESS PLM AND ERP DATA", type="primary", width="stretch"):
        if plm_file is None or erp_file is None:
            st.error("Please upload both the PLM and ERP workbooks.")
        else:
            try:
                pb, eb = plm_file.getvalue(), erp_file.getvalue()
                ps, es = read_workbook(pb), read_workbook(eb)
                st.session_state.plm_sheets, st.session_state.erp_sheets = ps, es
                st.session_state.plm_bytes, st.session_state.erp_bytes = pb, eb
                st.session_state.plm_filename, st.session_state.erp_filename = plm_file.name, erp_file.name
                data_map = prepare_data(ps, es)
                results = build_results(data_map, es)
                fingerprint = hashlib.sha256(pb + eb).hexdigest()
                metrics_data = {
                    "BOM Mismatches": int((results["BOM"].get("BOM_Status", pd.Series(dtype=str)) == "Mismatch").sum()),
                    "Inventory Stockout Risk": int((results["Inventory"].get("Inventory_Risk", pd.Series(dtype=str)) == "Stockout Risk").sum()),
                    "MRP Shortages": int(results["MRP"].get("MRP_Status", pd.Series(dtype=str)).isin(["Shortage", "Critical Shortage"]).sum()),
                    "PO Delivery Risks": int(results["Purchase"].get("Delivery_Risk", pd.Series(dtype=str)).isin(["Delayed", "Critical Delay", "Overdue"]).sum()),
                    "Production Risks": int(results["Production"].get("Production_Risk", pd.Series(dtype=str)).isin(["Delayed", "Material Shortage"]).sum())
                }
                tables_data = {k: v.to_dict("records") for k, v in results.items()}
                report_id = save_report(plm_file.name, erp_file.name, fingerprint, metrics_data, tables_data, pb, eb)
                st.success(f"Workbooks processed successfully. Report: {report_id}")
                st.subheader("Detected Workbook Sheets")
                st.write("PLM sheets:", list(ps.keys()))
                st.write("ERP sheets:", list(es.keys()))
                st.subheader("Data Recognition Check")
                for key, df in data_map.items():
                    if df.empty:
                        st.error(f"{key}: required sheet was not detected.")
                    else:
                        st.success(f"{key}: {len(df):,} source records detected.")
                        st.caption("Columns: " + ", ".join(map(str, df.columns)))
                st.subheader("Analysis Output Check")
                for key, df in results.items():
                    st.write(f"{key}: {len(df):,} analysed rows" if not df.empty else f"{key}: analysis could not be generated; check required columns")
            except Exception as exc:
                st.error(f"Processing error: {exc}")

# ============================================================
# LOAD CURRENT DATA
# ============================================================
data = None
results = {k: pd.DataFrame() for k in ["BOM", "Inventory", "MRP", "Purchase", "ECO", "Supplier", "Production"]}
if st.session_state.plm_sheets is not None and st.session_state.erp_sheets is not None:
    data = prepare_data(st.session_state.plm_sheets, st.session_state.erp_sheets)
    results = build_results(data, st.session_state.erp_sheets)
bom, inventory, mrp = results["BOM"], results["Inventory"], results["MRP"]
purchase, eco, supplier, production = results["Purchase"], results["ECO"], results["Supplier"], results["Production"]

# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================
if page == "Executive Dashboard":
    st.header("Executive Dashboard")
    st.caption("A live overview of engineering, material, procurement, supplier and production health.")
    if data is None:
        st.warning("Upload and process the PLM and ERP workbooks first.")
        st.info("Go to **Upload PLM & ERP Data** in the navigation menu. The dashboard uses two workbook uploads only.")
    else:
        st.caption(f"PLM: {st.session_state.plm_filename}  |  ERP: {st.session_state.erp_filename}")

        # Build a unified alert register. Only actual risk statuses are counted as risks.
        alert_frames = []
        def add_alerts(frame, area, status_col, red_values, amber_values=None, id_candidates=None):
            if frame is None or frame.empty or status_col not in frame.columns:
                return
            id_col = find_column(frame, id_candidates or ["item_code", "Component_ID", "Child Part Number", "name", "work_order", "po_no", "supplier"])
            temp = pd.DataFrame()
            temp["Area"] = area
            temp["Record"] = frame[id_col].astype(str) if id_col else [f"Record {i+1}" for i in range(len(frame))]
            temp["Status"] = frame[status_col].fillna("Data Missing").astype(str)
            temp["Priority"] = "Low"
            temp.loc[temp["Status"].isin(amber_values or []), "Priority"] = "Medium"
            temp.loc[temp["Status"].isin(red_values), "Priority"] = "High"
            temp.loc[temp["Status"].str.contains("critical", case=False, na=False), "Priority"] = "Critical"
            temp.loc[temp["Status"].str.contains("missing|unknown", case=False, na=False), "Priority"] = "Unclassified"
            alert_frames.append(temp)

        add_alerts(bom, "BOM", "BOM_Status", ["Mismatch"])
        add_alerts(inventory, "Inventory", "Inventory_Risk", ["Stockout Risk"], ["Data Missing"])
        add_alerts(mrp, "MRP", "MRP_Status", ["Shortage", "Critical Shortage"])
        add_alerts(purchase, "Purchase Orders", "Delivery_Risk", ["Delayed", "Critical Delay", "Overdue"], ["Open", "Date Missing"])
        add_alerts(eco, "Engineering Change", "ECO_Impact", ["Review Required"], ["Change Detected", "Data Missing"])
        add_alerts(supplier, "Supplier", "Supplier_Risk", ["High Risk"], ["Medium Risk", "Performance Data Missing"])
        add_alerts(production, "Production", "Production_Risk", ["Delayed", "Material Shortage"], ["Not Started", "Date Missing"])
        alerts = pd.concat(alert_frames, ignore_index=True) if alert_frames else pd.DataFrame(columns=["Area", "Record", "Status", "Priority"])
        risk_count = int(alerts["Priority"].isin(["High", "Critical"]).sum()) if not alerts.empty else 0
        medium_count = int((alerts["Priority"] == "Medium").sum()) if not alerts.empty else 0
        healthy_count = int((alerts["Priority"] == "Low").sum()) if not alerts.empty else 0
        total_records = len(alerts)

        # Top KPI row
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Records Analysed", f"{total_records:,}")
        k2.metric("High / Critical Risks", f"{risk_count:,}", delta="Needs action" if risk_count else "No high risk", delta_color="inverse" if risk_count else "normal")
        k3.metric("Medium Priority", f"{medium_count:,}")
        k4.metric("Healthy / Normal", f"{healthy_count:,}")
        k5.metric("Risk Areas", f"{int(alerts.loc[alerts['Priority'].isin(['High','Critical']), 'Area'].nunique()) if not alerts.empty else 0}/7")

        # Status banner
        if risk_count:
            st.markdown(f"""<div style="background:#FDE8E7;border:1px solid #F3B5B2;border-left:7px solid {RED};padding:14px 18px;border-radius:12px;margin:10px 0 18px 0;color:#8F1717"><b>⚠ ACTION REQUIRED:</b> {risk_count} high/critical risk record(s) detected across the integrated PLM–ERP data. Review the red items and priority list below.</div>""", unsafe_allow_html=True)
        else:
            st.markdown(f"""<div style="background:#E4F5E9;border:1px solid #B8E2C4;border-left:7px solid {GREEN};padding:14px 18px;border-radius:12px;margin:10px 0 18px 0;color:#176B35"><b>✓ ALL CLEAR:</b> No high/critical risks were detected in the uploaded records. Continue monitoring medium-priority items.</div>""", unsafe_allow_html=True)

        # Area-specific operational KPIs
        st.subheader("Operational Health at a Glance")
        operational = [
            ("BOM mismatches", int((bom["BOM_Status"] == "Mismatch").sum()) if not bom.empty else None),
            ("Inventory stockout", int((inventory["Inventory_Risk"] == "Stockout Risk").sum()) if not inventory.empty else None),
            ("MRP shortages", int(mrp["MRP_Status"].isin(["Shortage", "Critical Shortage"]).sum()) if not mrp.empty else None),
            ("PO delivery delays", int(purchase["Delivery_Risk"].isin(["Delayed", "Critical Delay", "Overdue"]).sum()) if not purchase.empty else None),
            ("Supplier high risk", int((supplier["Supplier_Risk"] == "High Risk").sum()) if not supplier.empty else None),
            ("Production delays", int(production["Production_Risk"].isin(["Delayed", "Material Shortage"]).sum()) if not production.empty else None)
        ]
        cols = st.columns(3)
        for i, (label, value) in enumerate(operational):
            with cols[i % 3]:
                if value is None:
                    st.info(f"{label}: Data unavailable")
                elif value > 0:
                    st.markdown(f"<div style='background:#FDE8E7;border-left:5px solid {RED};padding:12px;border-radius:10px;margin:4px 0 10px 0;color:#8F1717'><b>{label}</b><br><span style='font-size:25px;font-weight:800'>{value}</span> <span>risk record(s)</span></div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div style='background:#E4F5E9;border-left:5px solid {GREEN};padding:12px;border-radius:10px;margin:4px 0 10px 0;color:#176B35'><b>{label}</b><br><span style='font-size:25px;font-weight:800'>0</span> <span>risk record(s)</span></div>", unsafe_allow_html=True)

        # Compact 3-column chart grid: two portfolio charts + seven module charts.
        st.divider()
        st.subheader("Integrated Risk & Performance Overview")

        # Row 1: portfolio charts and BOM comparison.
        chart_row_1 = st.columns(3, gap="small")
        with chart_row_1[0]:
            if not alerts.empty:
                priority_counts = alerts["Priority"].value_counts().reindex(
                    ["Critical", "High", "Medium", "Low", "Unclassified"], fill_value=0
                ).reset_index()
                priority_counts.columns = ["Priority", "Records"]
                fig = px.pie(
                    priority_counts, names="Priority", values="Records", hole=.58,
                    color="Priority",
                    color_discrete_map={"Critical": "#7F0000", "High": RED, "Medium": AMBER, "Low": GREEN, "Unclassified": "#78909C"}
                )
                fig.update_traces(
                    textposition="inside", textinfo="percent+label",
                    marker=dict(line=dict(color="white", width=2))
                )
                fig.update_layout(
                    height=230, title="Priority Distribution", showlegend=False,
                    paper_bgcolor="white", plot_bgcolor="white",
                    margin=dict(t=42, b=8, l=8, r=8), font=dict(size=10)
                )
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            else:
                st.info("Priority distribution will appear when mapped records are available.")

        with chart_row_1[1]:
            if not alerts.empty:
                area_counts = alerts.groupby(["Area", "Priority"]).size().reset_index(name="Records")
                fig = px.bar(
                    area_counts, x="Area", y="Records", color="Priority", barmode="stack",
                    color_discrete_map={"Critical": "#7F0000", "High": RED, "Medium": AMBER, "Low": GREEN, "Unclassified": "#78909C"},
                    title="Risk by Functional Area"
                )
                fig.update_layout(
                    height=230, paper_bgcolor="white", plot_bgcolor="white",
                    margin=dict(t=42, b=8, l=8, r=8),
                    xaxis_title="", yaxis_title="Records", font=dict(size=9),
                    title=dict(font=dict(size=13)), legend_title_text=""
                )
                st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
            else:
                st.info("Area comparison will appear when mapped records are available.")

        with chart_row_1[2]:
            show_chart(bom, "BOM_Status", "1. EBOM–MBOM Matching")

        # Rows 2 and 3: six remaining functional module charts.
        module_chart_rows = [
            [
                (inventory, "Inventory_Risk", "2. Inventory Stock Position"),
                (mrp, "MRP_Status", "3. MRP Material Shortages"),
                (purchase, "Delivery_Risk", "4. Purchase Order Delivery Risk")
            ],
            [
                (eco, "ECO_Impact", "5. Engineering Change Impact"),
                (supplier, "Supplier_Risk", "6. Supplier Performance"),
                (production, "Production_Risk", "7. Production Schedule Risk")
            ]
        ]
        for chart_row in module_chart_rows:
            columns = st.columns(3, gap="small")
            for col, (chart_df, chart_column, chart_title) in zip(columns, chart_row):
                with col:
                    show_chart(chart_df, chart_column, chart_title)

        # Priority queue with explicit colour coding
        st.divider(); st.subheader("Priority Action Queue")
        if alerts.empty:
            st.info("No mapped status records are available for the priority queue.")
        else:
            priority_order = pd.Categorical(alerts["Priority"], categories=["Critical", "High", "Medium", "Low", "Unclassified"], ordered=True)
            priority_view = alerts.assign(_sort=priority_order).sort_values("_sort").drop(columns="_sort")
            priority_view = priority_view[priority_view["Priority"].isin(["Critical", "High", "Medium"])].head(100)
            if priority_view.empty:
                st.success("No critical, high or medium priority actions are currently flagged.")
            else:
                st.dataframe(priority_view.style.map(_cell_status_style), width="stretch", hide_index=True)
                st.caption("Priority is assigned from the status fields available in the uploaded workbooks. Missing values are not treated as healthy.")

        # Expandable detailed source tables
        st.divider(); st.subheader("Detailed Analysis Records")
        with st.expander("BOM Comparison"): show_table(bom, "EBOM–MBOM")
        with st.expander("Inventory Details"): show_table(inventory, "Inventory")
        with st.expander("MRP Details"): show_table(mrp, "MRP")
        with st.expander("Purchase Order Details"): show_table(purchase, "Purchase Orders")
        with st.expander("ECO Impact Details"): show_table(eco, "ECO Impact")
        with st.expander("Supplier Details"): show_table(supplier, "Supplier Performance")
        with st.expander("Production Details"): show_table(production, "Production")

# ============================================================
# INDIVIDUAL ANALYSIS PAGES
# ============================================================
elif page in ["BOM Comparison", "Inventory Risk", "MRP Analysis", "Purchase Order Risk", "ECO Impact", "Supplier Performance", "Production Risk"]:
    if data is None:
        st.warning("Upload and process workbooks first.")
    elif page == "BOM Comparison":
        show_table(bom, "EBOM–MBOM Comparison"); show_chart(bom, "BOM_Status", "BOM Status")
    elif page == "Inventory Risk":
        show_table(inventory, "Inventory Risk Details"); show_chart(inventory, "Inventory_Risk", "Inventory Stock Position")
        if not inventory.empty:
            st.caption("The supplied ERPNext inventory export has no reorder-level or safety-stock column. The dashboard therefore flags non-positive projected stock as stockout risk instead of inventing a reorder threshold.")
    elif page == "MRP Analysis":
        show_table(mrp, "MRP Material Requirements")
        if not mrp.empty:
            metric([("Total Shortage Qty", round(mrp["Shortage_Qty"].sum(), 2)), ("Shortage Records", int(mrp["MRP_Status"].isin(["Shortage", "Critical Shortage"]).sum())), ("Covered Records", int((mrp["MRP_Status"] == "Covered").sum()))])
            show_chart(mrp, "MRP_Status", "MRP Status")
    elif page == "Purchase Order Risk":
        show_table(purchase, "Purchase Orders"); show_chart(purchase, "Delivery_Risk", "Delivery Risk")
    elif page == "ECO Impact":
        show_table(eco, "Engineering Change Impact"); show_chart(eco, "ECO_Impact", "ECO Impact")
    elif page == "Supplier Performance":
        show_table(supplier, "Supplier Performance Records"); show_chart(supplier, "Supplier_Risk", "Supplier Risk")
    elif page == "Production Risk":
        show_table(production, "Production Schedule Risk"); show_chart(production, "Production_Risk", "Production Risk")

# ============================================================
# DATA EXPLORER
# ============================================================
elif page == "Data Explorer":
    st.header("Data Explorer")
    if data is None:
        st.warning("Upload workbooks first.")
    else:
        source = st.selectbox("Select mapped data sheet", list(data.keys()))
        df = data[source]
        show_table(df, source)
        if not df.empty:
            st.download_button("Download CSV", data=df.to_csv(index=False).encode("utf-8"), file_name=branded_filename(f"{source}.csv"), mime="text/csv")

# ============================================================
# SAVED REPORTS & HISTORY
# ============================================================
elif page == "Saved Reports & History":
    st.header("Saved Reports & History")
    try:
        reports = get_reports()
        if not reports:
            st.info("No saved reports available.")
        else:
            report_df = pd.DataFrame(reports, columns=["Report ID", "Created At", "PLM Workbook", "ERP Workbook"])
            st.dataframe(report_df, width="stretch", hide_index=True)
            selected_id = st.selectbox("Select report", [r[0] for r in reports])
            row = load_report(selected_id)
            if row:
                st.write("Created:", row[1]); st.write("PLM file:", row[2]); st.write("ERP file:", row[3])
                try:
                    saved_metrics = json.loads(row[4] or "{}")
                    saved_tables = json.loads(row[5] or "{}")
                    st.subheader("Saved KPIs")
                    metric(list(saved_metrics.items()))
                    if saved_tables:
                        st.subheader("Export All Saved Tables")
                        st.caption("Download the seven available analysis tables together in one formatted Excel worksheet.")
                        all_tables_excel = build_all_tables_excel(saved_tables)
                        st.download_button(
                            "Download All Reports (Excel)",
                            data=add_excel_attribution(all_tables_excel),
                            file_name=branded_filename(f"{selected_id}_All_Reports.xlsx"),
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key=f"download_all_reports_{selected_id}",
                            help="Exports all saved analysis tables vertically in one worksheet."
                        )
                    st.subheader("Saved Tables")
                    for name, records in saved_tables.items():
                        with st.expander(name):
                            st.dataframe(pd.DataFrame(records), width="stretch")
                except Exception as exc:
                    st.error(f"Could not read report: {exc}")
                c1, c2 = st.columns(2)
                with c1:
                    if row[6]: st.download_button("Download PLM Workbook", data=add_excel_attribution(row[6]) if str(row[2]).lower().endswith(".xlsx") else row[6], file_name=branded_filename(row[2]))
                with c2:
                    if row[7]: st.download_button("Download ERP Workbook", data=add_excel_attribution(row[7]) if str(row[3]).lower().endswith(".xlsx") else row[7], file_name=branded_filename(row[3]))
                if st.checkbox("Confirm report deletion"):
                    if st.button("Delete Report"):
                        delete_report(selected_id); st.success("Report deleted."); st.rerun()
    except Exception as exc:
        st.error(f"Report history error: {exc}")

# ============================================================
# FOOTER
# ============================================================
st.markdown("""
<div class="footer">PLM–ERP Intelligence Dashboard | Developed by TEJESHWINI KALEKAR</div>
""", unsafe_allow_html=True)
