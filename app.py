import streamlit as st
import pandas as pd
import plotly.express as px
import sqlite3
import json
import hashlib
import io
import os
from datetime import date, datetime
from pathlib import Path

# ============================================================
# PLM–ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWNI KALEKAR
# ============================================================

st.set_page_config(
    page_title="PLM–ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide"
)

RED = "#B71C1C"
AMBER = "#F9A825"
GREEN = "#1B5E20"
GREY = "#546E7A"
BLUE = "#1565C0"

TODAY = pd.Timestamp(date.today())

# Use a persistent mounted path in deployment.
DB_PATH = os.environ.get("DB_PATH", "plm_erp_reports.db")

st.markdown("""
<style>
.stApp {background-color:#F4F6F9;}
.block-container {padding-top:1rem;}
h1,h2,h3 {color:#17324D;}
[data-testid="stMetric"] {
    background:white;
    border:1px solid #DCE3EA;
    padding:14px;
    border-radius:10px;
}
.high-risk {
    background-color:#B71C1C !important;
    color:white !important;
}
.medium-risk {
    background-color:#F9A825 !important;
    color:#212121 !important;
}
.low-risk {
    background-color:#1B5E20 !important;
    color:white !important;
}
.unknown-risk {
    background-color:#546E7A !important;
    color:white !important;
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# DATABASE: SAVE REPORTS AND RESULTS
# ============================================================

def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id TEXT PRIMARY KEY,
            created_at TEXT,
            plm_filename TEXT,
            erp_filename TEXT,
            fingerprint TEXT UNIQUE,
            metrics TEXT,
            tables_json TEXT,
            plm_file BLOB,
            erp_file BLOB
        )
    """)
    conn.commit()
    return conn


def save_report(report_id, plm_name, erp_name, fingerprint,
                metrics, tables, plm_bytes, erp_bytes):

    conn = get_connection()

    tables_json = {
        name: df.to_json(orient="split", date_format="iso")
        for name, df in tables.items()
    }

    conn.execute("""
        INSERT OR IGNORE INTO reports
        (report_id, created_at, plm_filename, erp_filename,
         fingerprint, metrics, tables_json, plm_file, erp_file)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        report_id,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        plm_name,
        erp_name,
        fingerprint,
        json.dumps(metrics),
        json.dumps(tables_json),
        plm_bytes,
        erp_bytes
    ))

    conn.commit()
    conn.close()


def get_reports():
    conn = get_connection()
    rows = conn.execute("""
        SELECT report_id, created_at, plm_filename,
               erp_filename, metrics
        FROM reports
        ORDER BY created_at DESC
    """).fetchall()
    conn.close()

    output = []

    for row in rows:
        try:
            metrics = json.loads(row[4])
        except Exception:
            metrics = {}

        output.append({
            "Report_ID": row[0],
            "Created_At": row[1],
            "PLM_File": row[2],
            "ERP_File": row[3],
            "High_Risk": metrics.get("High_Risk", 0),
            "Medium_Risk": metrics.get("Medium_Risk", 0),
            "Low_Risk": metrics.get("Low_Risk", 0),
            "Unknown": metrics.get("Unknown", 0)
        })

    return pd.DataFrame(output)


def load_report(report_id):
    conn = get_connection()

    row = conn.execute("""
        SELECT metrics, tables_json, plm_file, erp_file
        FROM reports WHERE report_id=?
    """, (report_id,)).fetchone()

    conn.close()

    if row is None:
        return None

    metrics = json.loads(row[0])
    raw_tables = json.loads(row[1])

    tables = {
        name: pd.read_json(io.StringIO(value), orient="split")
        for name, value in raw_tables.items()
    }

    return {
        "metrics": metrics,
        "tables": tables,
        "plm_file": row[2],
        "erp_file": row[3]
    }


def delete_report(report_id):
    conn = get_connection()
    conn.execute("DELETE FROM reports WHERE report_id=?", (report_id,))
    conn.commit()
    conn.close()


# ============================================================
# COLUMN MAPPING
# ============================================================

ALIASES = {
    "component_id": [
        "component_id", "component id", "part_id", "part id",
        "item_code", "item code", "component_code",
        "part_number", "material_code", "item_id"
    ],
    "product_id": [
        "product_id", "product id", "assembly_id",
        "parent_item", "product_code"
    ],
    "quantity": [
        "quantity", "qty", "bom_qty",
        "component_quantity", "usage_quantity"
    ],
    "required_quantity": [
        "required_quantity", "demand_qty",
        "planned_quantity", "requirement_qty"
    ],
    "available_stock": [
        "available_stock", "on_hand", "stock",
        "quantity_on_hand", "actual_stock"
    ],
    "reserved_stock": [
        "reserved_stock", "allocated_stock",
        "reserved_qty", "reserved"
    ],
    "open_po_quantity": [
        "open_po_quantity", "open_po_qty",
        "pending_po_qty", "po_open_qty"
    ],
    "old_quantity": [
        "old_quantity", "previous_quantity",
        "qty_old", "qty_before"
    ],
    "new_quantity": [
        "new_quantity", "updated_quantity",
        "qty_new", "qty_after"
    ],
    "production_quantity": [
        "production_quantity", "order_quantity",
        "batch_quantity", "planned_qty"
    ],
    "po_number": [
        "po_number", "purchase_order",
        "purchase_order_number"
    ],
    "supplier_id": [
        "supplier_id", "vendor_id", "supplier_code"
    ],
    "supplier_name": [
        "supplier_name", "vendor_name"
    ],
    "expected_delivery_date": [
        "expected_delivery_date", "promised_date",
        "delivery_date", "due_date"
    ],
    "actual_delivery_date": [
        "actual_delivery_date", "received_date",
        "actual_receipt_date"
    ],
    "required_date": [
        "required_date", "material_required_date",
        "need_by_date", "requirement_date"
    ],
    "eco_id": [
        "eco_id", "ecn", "change_order",
        "engineering_change_id"
    ],
    "eco_status": [
        "eco_status", "change_status", "approval_status"
    ],
    "effective_date": [
        "effective_date", "implementation_date"
    ],
    "production_order_id": [
        "production_order_id", "production_order",
        "work_order"
    ],
    "production_start_date": [
        "production_start_date", "start_date"
    ],
    "production_end_date": [
        "production_end_date", "finish_date",
        "completion_date"
    ],
    "status": [
        "status", "order_status", "production_status"
    ]
}


def norm(value):
    return "".join(ch for ch in str(value).lower() if ch.isalnum())


def find_col(df, key):
    if df is None or df.empty:
        return None

    aliases = {norm(x) for x in ALIASES.get(key, [key])}

    for col in df.columns:
        if norm(col) in aliases:
            return col

    return None


def get_series(df, key, default=None):
    col = find_col(df, key)

    if col is None:
        return pd.Series([default] * len(df), index=df.index)

    return df[col]


def numeric(series):
    return pd.to_numeric(series, errors="coerce")


def date_series(series):
    return pd.to_datetime(series, errors="coerce")


def canonical(df, keys):
    result = pd.DataFrame(index=df.index)

    for key in keys:
        col = find_col(df, key)

        if col is not None:
            result[key] = df[col]

    return result


# ============================================================
# WORKBOOK READER
# ============================================================

def read_workbook(uploaded):
    if uploaded is None:
        return {}

    uploaded.seek(0)

    if uploaded.name.lower().endswith(".csv"):
        return {"CSV": pd.read_csv(uploaded)}

    return pd.read_excel(uploaded, sheet_name=None)


def choose_sheet(sheets, keywords):
    for name, df in sheets.items():
        sheet_name = norm(name)

        if any(norm(word) in sheet_name for word in keywords):
            if not df.empty:
                return df.copy()

    return pd.DataFrame()


def show_table(df):
    if df is None or df.empty:
        st.info("No matching records found.")
    else:
        st.dataframe(df, use_container_width=True, hide_index=True)


# ============================================================
# RISK COLOURING
# ============================================================

def risk_style(value):
    value = str(value).lower()

    if value in ["high", "critical", "overdue"]:
        return "background-color:#B71C1C;color:white;font-weight:bold"

    if value in ["medium", "moderate"]:
        return "background-color:#F9A825;color:#212121;font-weight:bold"

    if value in ["low", "on time", "on time / early", "covered"]:
        return "background-color:#1B5E20;color:white;font-weight:bold"

    return "background-color:#546E7A;color:white;font-weight:bold"


def colour_table(df, risk_columns):
    if df.empty:
        show_table(df)
        return

    def style_row(row):
        risk_value = None

        for column in risk_columns:
            if column in row.index:
                risk_value = row[column]
                break

        colour = risk_style(risk_value)

        return [colour] * len(row)

    st.dataframe(
        df.style.apply(style_row, axis=1),
        use_container_width=True,
        hide_index=True
    )


def risk_counts(tables):
    values = []

    for df in tables.values():
        for col in [
            "Risk", "Delivery_Risk",
            "Schedule_Risk", "Delivery_Status"
        ]:
            if col in df.columns:
                values.extend(df[col].dropna().astype(str).tolist())

    counts = {"High_Risk": 0, "Medium_Risk": 0,
              "Low_Risk": 0, "Unknown": 0}

    for value in values:
        value = value.lower()

        if value in ["high", "critical", "overdue", "late"]:
            counts["High_Risk"] += 1
        elif value in ["medium", "moderate"]:
            counts["Medium_Risk"] += 1
        elif value in ["low", "on time", "on time / early", "covered"]:
            counts["Low_Risk"] += 1
        elif value in ["unknown", "nan", "none"]:
            counts["Unknown"] += 1

    return counts


# ============================================================
# HEADER AND SIDEBAR
# ============================================================

st.title("📊 PLM–ERP Intelligence Dashboard")
st.caption(
    "Material planning | Engineering change impact | "
    "Procurement | Supplier | Production"
)

st.markdown("**Developed by TEJESHWNI KALEKAR**")

with st.sidebar:
    st.header("Workbook Upload")

    plm_file = st.file_uploader(
        "Upload PLM workbook",
        type=["xlsx", "xls", "csv"],
        key="plm_upload"
    )

    erp_file = st.file_uploader(
        "Upload ERP workbook",
        type=["xlsx", "xls", "csv"],
        key="erp_upload"
    )

    st.divider()

    page = st.radio(
        "Dashboard Sections",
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

    st.caption("Manual workbook upload analysis")


# ============================================================
# SAVED REPORT HISTORY
# ============================================================

if page == "Saved Reports & History":

    st.header("📁 Saved Reports & Analysis History")

    history = get_reports()

    if history.empty:
        st.info("No saved reports yet. Upload PLM and ERP workbooks to create your first report.")

    else:
        st.dataframe(
            history,
            use_container_width=True,
            hide_index=True
        )

        report_ids = history["Report_ID"].tolist()

        selected_report = st.selectbox(
            "Select a saved report",
            report_ids
        )

        saved = load_report(selected_report)

        if saved:
            st.subheader(f"Report: {selected_report}")

            metrics = saved["metrics"]

            metric_cols = st.columns(4)
            metric_cols[0].metric("High Risk", metrics.get("High_Risk", 0))
            metric_cols[1].metric("Medium Risk", metrics.get("Medium_Risk", 0))
            metric_cols[2].metric("Low Risk", metrics.get("Low_Risk", 0))
            metric_cols[3].metric("Unknown", metrics.get("Unknown", 0))

            st.subheader("Saved Analysis Tables")

            for name, df in saved["tables"].items():
                with st.expander(name.replace("_", " ")):
                    show_table(df)

            output = io.BytesIO()

            with pd.ExcelWriter(output, engine="openpyxl") as writer:
                for name, df in saved["tables"].items():
                    df.to_excel(
                        writer,
                        sheet_name=name[:31],
                        index=False
                    )

            st.download_button(
                "Download saved analysis as Excel",
                data=output.getvalue(),
                file_name=f"{selected_report}_Analysis.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

            st.divider()

            if st.button("Delete selected report", type="secondary"):
                delete_report(selected_report)
                st.success("Report deleted.")
                st.rerun()

        st.subheader("Compare Two Reports")

        if len(report_ids) >= 2:
            col1, col2 = st.columns(2)

            first_id = col1.selectbox(
                "Previous report",
                report_ids,
                key="compare_first"
            )

            second_id = col2.selectbox(
                "Latest report",
                report_ids,
                key="compare_second",
                index=0
            )

            if first_id != second_id:
                first = load_report(first_id)
                second = load_report(second_id)

                if first and second:
                    comparison = pd.DataFrame([
                        {
                            "Risk Category": "High",
                            "Previous": first["metrics"].get("High_Risk", 0),
                            "Latest": second["metrics"].get("High_Risk", 0)
                        },
                        {
                            "Risk Category": "Medium",
                            "Previous": first["metrics"].get("Medium_Risk", 0),
                            "Latest": second["metrics"].get("Medium_Risk", 0)
                        },
                        {
                            "Risk Category": "Low",
                            "Previous": first["metrics"].get("Low_Risk", 0),
                            "Latest": second["metrics"].get("Low_Risk", 0)
                        },
                        {
                            "Risk Category": "Unknown",
                            "Previous": first["metrics"].get("Unknown", 0),
                            "Latest": second["metrics"].get("Unknown", 0)
                        }
                    ])

                    show_table(comparison)

                    st.plotly_chart(
                        px.bar(
                            comparison,
                            x="Risk Category",
                            y=["Previous", "Latest"],
                            barmode="group",
                            title="Risk Comparison Between Reports"
                        ),
                        use_container_width=True
                    )

        else:
            st.info("Upload at least two different reports to compare them.")

    st.stop()


# ============================================================
# REQUIRE TWO WORKBOOKS
# ============================================================

if plm_file is None or erp_file is None:
    st.info("Upload one PLM workbook and one ERP workbook to begin.")

    st.markdown("""
    **PLM workbook sheets**
    - EBOM
    - ECO
    - Product_Master

    **ERP workbook sheets**
    - MBOM
    - Inventory
    - MRP
    - Purchase_Orders
    - Supplier_Performance
    - Production_Orders
    """)

    st.stop()


# ============================================================
# READ WORKBOOKS
# ============================================================

try:
    plm_sheets = read_workbook(plm_file)
    erp_sheets = read_workbook(erp_file)

except Exception as error:
    st.error(f"Unable to read workbook: {error}")
    st.stop()


plm_bom = choose_sheet(plm_sheets, ["ebom", "bom"])
plm_eco = choose_sheet(plm_sheets, ["eco", "ecn", "engineeringchange"])

erp_mbom = choose_sheet(erp_sheets, ["mbom", "manufacturingbom"])
erp_inventory = choose_sheet(erp_sheets, ["inventory", "stock"])
erp_mrp = choose_sheet(erp_sheets, ["mrp", "materialrequirement"])
erp_po = choose_sheet(erp_sheets, ["purchaseorder", "procurement"])
erp_supplier = choose_sheet(erp_sheets, ["supplier", "vendor"])
erp_production = choose_sheet(erp_sheets, ["productionorder", "workorder"])


# ============================================================
# 1. EBOM–MBOM MATCHING
# ============================================================

bom = pd.DataFrame()

if not plm_bom.empty and not erp_mbom.empty:

    p = canonical(plm_bom, ["component_id", "product_id", "quantity"])
    e = canonical(erp_mbom, ["component_id", "product_id", "quantity"])

    if "component_id" in p and "component_id" in e:

        p["component_id"] = p["component_id"].astype(str).str.strip()
        e["component_id"] = e["component_id"].astype(str).str.strip()

        join = ["component_id"]

        if "product_id" in p and "product_id" in e:
            join.append("product_id")

        p = p.drop_duplicates(join)
        e = e.drop_duplicates(join)

        if "quantity" in p:
            p = p.rename(columns={"quantity": "PLM_Quantity"})

        if "quantity" in e:
            e = e.rename(columns={"quantity": "ERP_Quantity"})

        bom = p.merge(e, on=join, how="outer", indicator=True)

        bom["Match_Status"] = bom["_merge"].map({
            "both": "Matched",
            "left_only": "PLM only",
            "right_only": "ERP only"
        })

        if "PLM_Quantity" in bom and "ERP_Quantity" in bom:
            bom["Quantity_Difference"] = (
                numeric(bom["ERP_Quantity"]) -
                numeric(bom["PLM_Quantity"])
            )

        bom = bom.drop(columns="_merge")

        bom = bom.rename(columns={
            "component_id": "Component_ID",
            "product_id": "Product_ID"
        })


# ============================================================
# 2. INVENTORY
# ============================================================

inventory = pd.DataFrame()

if not erp_inventory.empty:

    inv = canonical(
        erp_inventory,
        ["component_id", "available_stock", "reserved_stock"]
    )

    if "component_id" in inv and "available_stock" in inv:

        inventory["Component_ID"] = inv["component_id"]
        inventory["Available_Stock"] = numeric(inv["available_stock"])

        inventory["Reserved_Stock"] = (
            numeric(inv["reserved_stock"]).fillna(0)
            if "reserved_stock" in inv else 0
        )

        inventory["Net_Available"] = (
            inventory["Available_Stock"] -
            inventory["Reserved_Stock"]
        )

        inventory["Stock_Risk"] = inventory["Net_Available"].apply(
            lambda x: "Unknown" if pd.isna(x)
            else ("High" if x <= 0 else "Low")
        )

        inventory = inventory.drop_duplicates("Component_ID")


# ============================================================
# 3. MRP
# ============================================================

mrp = pd.DataFrame()

if not erp_mrp.empty:

    m = canonical(
        erp_mrp,
        [
            "component_id", "required_quantity",
            "available_stock", "reserved_stock",
            "open_po_quantity", "required_date"
        ]
    )

    if "component_id" in m and "required_quantity" in m:

        mrp["Component_ID"] = m["component_id"]
        mrp["Required_Quantity"] = numeric(m["required_quantity"])

        mrp["Available_Stock"] = (
            numeric(m["available_stock"])
            if "available_stock" in m else pd.NA
        )

        mrp["Reserved_Stock"] = (
            numeric(m["reserved_stock"]).fillna(0)
            if "reserved_stock" in m else 0
        )

        mrp["Open_PO_Quantity"] = (
            numeric(m["open_po_quantity"]).fillna(0)
            if "open_po_quantity" in m else 0
        )

        mrp["Net_Stock"] = (
            mrp["Available_Stock"] - mrp["Reserved_Stock"]
        )

        mrp["Total_Supply"] = (
            mrp["Net_Stock"] + mrp["Open_PO_Quantity"]
        )

        mrp["Shortage"] = (
            mrp["Required_Quantity"] - mrp["Total_Supply"]
        ).clip(lower=0)

        mrp["Coverage_Percent"] = (
            mrp["Total_Supply"] /
            mrp["Required_Quantity"].replace(0, pd.NA) * 100
        ).round(1)

        mrp["Risk"] = mrp["Shortage"].apply(
            lambda x: "Unknown" if pd.isna(x)
            else ("High" if x > 0 else "Low")
        )

        if "required_date" in m:
            mrp["Required_Date"] = date_series(
                m["required_date"]
            ).dt.strftime("%Y-%m-%d")


# ============================================================
# 4. PURCHASE ORDER DELIVERY RISK
# ============================================================

po = pd.DataFrame()

if not erp_po.empty:

    p = canonical(
        erp_po,
        [
            "po_number", "component_id", "supplier_id",
            "open_po_quantity", "expected_delivery_date",
            "actual_delivery_date", "required_date"
        ]
    )

    if "expected_delivery_date" in p:

        for key in [
            "po_number", "component_id", "supplier_id",
            "open_po_quantity"
        ]:
            if key in p:
                po[key] = p[key]

        po["Expected_Delivery_Date"] = date_series(
            p["expected_delivery_date"]
        )

        if "actual_delivery_date" in p:
            po["Actual_Delivery_Date"] = date_series(
                p["actual_delivery_date"]
            )

        if "required_date" in p:
            po["Required_Date"] = date_series(p["required_date"])

        po["Days_To_Expected"] = (
            po["Expected_Delivery_Date"] - TODAY
        ).dt.days

        def delivery_risk(row):
            expected = row["Expected_Delivery_Date"]

            if pd.isna(expected):
                return "Unknown"

            if pd.notna(row.get("Required_Date")):
                if expected > row["Required_Date"]:
                    return "High"

            days = row["Days_To_Expected"]

            if days < 0:
                return "High"
            if days <= 3:
                return "Medium"

            return "Low"

        po["Delivery_Risk"] = po.apply(delivery_risk, axis=1)

        if "Actual_Delivery_Date" in po:
            po["Actual_Delay_Days"] = (
                po["Actual_Delivery_Date"] -
                po["Expected_Delivery_Date"]
            ).dt.days

        for col in [
            "Expected_Delivery_Date",
            "Actual_Delivery_Date",
            "Required_Date"
        ]:
            if col in po:
                po[col] = po[col].dt.strftime("%Y-%m-%d")

        po = po.rename(columns={
            "po_number": "PO_Number",
            "component_id": "Component_ID",
            "supplier_id": "Supplier_ID",
            "open_po_quantity": "Open_PO_Quantity"
        })


# ============================================================
# 5. ENGINEERING CHANGE IMPACT
# ============================================================

eco = pd.DataFrame()

if not plm_eco.empty:

    c = canonical(
        plm_eco,
        [
            "component_id", "eco_id", "eco_status",
            "old_quantity", "new_quantity",
            "effective_date", "production_quantity"
        ]
    )

    if all(x in c for x in [
        "component_id", "old_quantity", "new_quantity"
    ]):

        eco["Component_ID"] = c["component_id"]
        eco["Old_Quantity"] = numeric(c["old_quantity"])
        eco["New_Quantity"] = numeric(c["new_quantity"])

        eco["Quantity_Change"] = (
            eco["New_Quantity"] - eco["Old_Quantity"]
        )

        eco["Production_Quantity"] = (
            numeric(c["production_quantity"])
            if "production_quantity" in c else 1
        )

        eco["Additional_Material_Requirement"] = (
            eco["Quantity_Change"].clip(lower=0) *
            eco["Production_Quantity"]
        )

        if "eco_id" in c:
            eco["ECO_ID"] = c["eco_id"]

        if "eco_status" in c:
            eco["ECO_Status"] = c["eco_status"]

        if "effective_date" in c:
            eco["Effective_Date"] = date_series(
                c["effective_date"]
            ).dt.strftime("%Y-%m-%d")

        eco["Risk"] = eco["Additional_Material_Requirement"].apply(
            lambda x: "Unknown" if pd.isna(x)
            else ("High" if x > 0 else "Low")
        )


# ============================================================
# 6. SUPPLIER PERFORMANCE
# ============================================================

supplier = pd.DataFrame()

if not erp_supplier.empty:

    s = canonical(
        erp_supplier,
        [
            "supplier_id", "supplier_name",
            "expected_delivery_date", "actual_delivery_date"
        ]
    )

    if all(x in s for x in [
        "supplier_id", "expected_delivery_date",
        "actual_delivery_date"
    ]):

        supplier["Supplier_ID"] = s["supplier_id"]

        if "supplier_name" in s:
            supplier["Supplier_Name"] = s["supplier_name"]

        expected = date_series(s["expected_delivery_date"])
        actual = date_series(s["actual_delivery_date"])

        supplier["Delay_Days"] = (actual - expected).dt.days

        supplier["Delivery_Status"] = supplier["Delay_Days"].apply(
            lambda x: "Unknown" if pd.isna(x)
            else ("High" if x > 0 else "Low")
        )


# ============================================================
# 7. PRODUCTION SCHEDULE
# ============================================================

production = pd.DataFrame()

if not erp_production.empty:

    pr = canonical(
        erp_production,
        [
            "production_order_id", "product_id",
            "production_quantity", "production_start_date",
            "production_end_date", "status"
        ]
    )

    if "production_order_id" in pr:

        production["Production_Order_ID"] = pr["production_order_id"]

        for key, label in [
            ("product_id", "Product_ID"),
            ("production_quantity", "Production_Quantity"),
            ("status", "Status")
        ]:
            if key in pr:
                production[label] = pr[key]

        if "production_start_date" in pr:
            production["Start_Date"] = date_series(
                pr["production_start_date"]
            )

        if "production_end_date" in pr:
            production["End_Date"] = date_series(
                pr["production_end_date"]
            )

            def schedule_risk(value):
                if pd.isna(value):
                    return "Unknown"

                days = (value.normalize() - TODAY.normalize()).days

                if days < 0:
                    return "High"
                if days <= 3:
                    return "Medium"

                return "Low"

            production["Schedule_Risk"] = production["End_Date"].apply(
                schedule_risk
            )

        for col in ["Start_Date", "End_Date"]:
            if col in production:
                production[col] = production[col].dt.strftime("%Y-%m-%d")


# ============================================================
# BUILD REPORT AND SAVE IT
# ============================================================

tables = {
    "BOM_Matching": bom,
    "Inventory": inventory,
    "MRP": mrp,
    "Purchase_Order_Risks": po,
    "Engineering_Change_Impact": eco,
    "Supplier_Performance": supplier,
    "Production_Schedule": production
}

metrics = risk_counts(tables)

plm_file.seek(0)
erp_file.seek(0)

plm_bytes = plm_file.getvalue()
erp_bytes = erp_file.getvalue()

fingerprint = hashlib.sha256(
    plm_bytes + erp_bytes
).hexdigest()

report_id = "RPT-" + fingerprint[:12].upper()

save_report(
    report_id,
    plm_file.name,
    erp_file.name,
    fingerprint,
    metrics,
    tables,
    plm_bytes,
    erp_bytes
)


# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================

if page == "Executive Dashboard":

    st.header("Executive Dashboard")

    st.caption(f"Current analysis report: {report_id}")

    cols = st.columns(4)
    cols[0].metric("🔴 High Risk", metrics["High_Risk"])
    cols[1].metric("🟠 Medium Risk", metrics["Medium_Risk"])
    cols[2].metric("🟢 Low Risk", metrics["Low_Risk"])
    cols[3].metric("⚪ Unknown", metrics["Unknown"])

    st.divider()

    # 1 BOM MATCHING
    st.subheader("1. EBOM–MBOM Component Matching")

    if not bom.empty:
        counts = bom["Match_Status"].value_counts().reset_index()
        counts.columns = ["Status", "Records"]

        st.plotly_chart(
            px.pie(
                counts,
                names="Status",
                values="Records",
                hole=0.4,
                color="Status",
                color_discrete_map={
                    "Matched": GREEN,
                    "PLM only": RED,
                    "ERP only": AMBER
                }
            ),
            use_container_width=True
        )
    else:
        st.warning("BOM data unavailable. Check EBOM and MBOM sheets.")

    # 2 INVENTORY
    st.subheader("2. Inventory Availability")

    if not inventory.empty:
        st.plotly_chart(
            px.bar(
                inventory,
                x="Component_ID",
                y="Net_Available",
                color="Stock_Risk",
                color_discrete_map={
                    "High": RED,
                    "Low": GREEN,
                    "Unknown": GREY
                },
                title="Net available inventory"
            ),
            use_container_width=True
        )
    else:
        st.warning("Inventory data unavailable.")

    # 3 MRP
    st.subheader("3. MRP Shortage and Supply Coverage")

    if not mrp.empty:
        metric([
            ("Shortage Lines", int((mrp["Shortage"] > 0).sum())),
            ("Total Shortage", f"{mrp['Shortage'].sum():,.0f}"),
            ("Average Coverage", f"{mrp['Coverage_Percent'].mean():.1f}%")
        ])

        st.plotly_chart(
            px.bar(
                mrp,
                x="Component_ID",
                y="Shortage",
                color="Risk",
                color_discrete_map={
                    "High": RED,
                    "Low": GREEN,
                    "Unknown": GREY
                },
                title="Material shortage by component"
            ),
            use_container_width=True
        )
    else:
        st.warning("MRP data unavailable.")

    # 4 PURCHASE ORDERS
    st.subheader("4. Purchase Order Delivery Risks")

    if not po.empty:
        risk = po["Delivery_Risk"].value_counts().reset_index()
        risk.columns = ["Risk", "Records"]

        st.plotly_chart(
            px.bar(
                risk,
                x="Risk",
                y="Records",
                color="Risk",
                color_discrete_map={
                    "High": RED,
                    "Medium": AMBER,
                    "Low": GREEN,
                    "Unknown": GREY
                }
            ),
            use_container_width=True
        )

        colour_table(po, ["Delivery_Risk"])
    else:
        st.warning("Purchase order data unavailable.")

    # 5 ECO
    st.subheader("5. Engineering Change Material Impact")

    if not eco.empty:
        st.metric(
            "Additional Material Requirement",
            f"{eco['Additional_Material_Requirement'].sum():,.0f}"
        )

        st.plotly_chart(
            px.bar(
                eco,
                x="Component_ID",
                y="Additional_Material_Requirement",
                color="Risk",
                color_discrete_map={
                    "High": RED,
                    "Low": GREEN,
                    "Unknown": GREY
                }
            ),
            use_container_width=True
        )
    else:
        st.warning("ECO data unavailable.")

    # 6 SUPPLIER
    st.subheader("6. Supplier Delivery Performance")

    if not supplier.empty:
        summary = supplier.groupby(
            "Supplier_ID", dropna=False
        ).agg(
            Deliveries=("Delay_Days", "count"),
            Average_Delay=("Delay_Days", "mean")
        ).reset_index()

        st.plotly_chart(
            px.bar(
                summary,
                x="Supplier_ID",
                y="Average_Delay",
                title="Average supplier delivery delay"
            ),
            use_container_width=True
        )

        colour_table(supplier, ["Delivery_Status"])
    else:
        st.warning("Supplier data unavailable.")

    # 7 PRODUCTION
    st.subheader("7. Production Schedule Risk")

    if not production.empty and "Schedule_Risk" in production:
        risk = production["Schedule_Risk"].value_counts().reset_index()
        risk.columns = ["Risk", "Orders"]

        st.plotly_chart(
            px.pie(
                risk,
                names="Risk",
                values="Orders",
                hole=0.4,
                color="Risk",
                color_discrete_map={
                    "High": RED,
                    "Medium": AMBER,
                    "Low": GREEN,
                    "Unknown": GREY
                }
            ),
            use_container_width=True
        )

        colour_table(production, ["Schedule_Risk"])
    else:
        st.warning("Production schedule data unavailable.")

    st.divider()

    st.success(f"Analysis saved. Report ID: {report_id}")

    st.info(
        "Risk classifications are based on the available uploaded data. "
        "Unknown means the required data is missing or invalid; it does "
        "not mean low risk."
    )


# ============================================================
# DETAIL PAGES
# ============================================================

elif page == "BOM Matching":
    st.header("EBOM–MBOM Matching")
    show_table(bom)

elif page == "Inventory and MRP":
    st.header("Inventory Availability")
    colour_table(inventory, ["Stock_Risk"])

    st.header("Material Requirements Planning")
    colour_table(mrp, ["Risk"])

elif page == "Purchase Order Risks":
    st.header("Purchase Order Delivery Risks")
    colour_table(po, ["Delivery_Risk"])

elif page == "Engineering Change Impact":
    st.header("Engineering Change Impact")
    st.write(
        "Additional material = max(New Quantity − Old Quantity, 0) "
        "× Production Quantity."
    )
    colour_table(eco, ["Risk"])

elif page == "Supplier Performance":
    st.header("Supplier Performance")
    colour_table(supplier, ["Delivery_Status"])

elif page == "Production Schedule":
    st.header("Production Schedule")
    colour_table(production, ["Schedule_Risk"])

elif page == "Data Explorer":

    st.header("Data Explorer")

    source = st.selectbox("Select workbook", ["PLM", "ERP"])

    sheets = plm_sheets if source == "PLM" else erp_sheets

    if sheets:
        sheet_name = st.selectbox("Select sheet", list(sheets.keys()))
        selected = sheets[sheet_name]

        st.write(
            f"Rows: {len(selected)} | Columns: {len(selected.columns)}"
        )

        show_table(selected)

        st.download_button(
            "Download selected sheet as CSV",
            selected.to_csv(index=False).encode("utf-8"),
            file_name=f"{sheet_name}.csv",
            mime="text/csv"
        )


# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "PLM–ERP Intelligence Dashboard | "
    "Developed by TEJESHWINI KALEKAR"
)
