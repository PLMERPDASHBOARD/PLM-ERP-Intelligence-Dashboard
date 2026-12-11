
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from io import BytesIO
import re

# ============================================================
# 1. PAGE CONFIGURATION AND DESIGN
# ============================================================

st.set_page_config(
    page_title="PLM–ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

RED = "#E53935"
GREEN = "#2E9D59"
AMBER = "#F4A62A"
BLUE = "#2878B5"
GREY = "#78909C"

st.markdown("""
<style>
.main-header {
    font-size: 30px;
    font-weight: 800;
    color: #17365D;
    margin-bottom: 0;
}
.sub-header {
    color: #65758B;
    font-size: 14px;
}
div[data-testid="stMetric"] {
    background: #F5F8FC;
    border: 1px solid #DCE5EF;
    padding: 14px;
    border-radius: 12px;
}
div[data-testid="stMetric"] label {
    color: #52657A;
}
div[data-testid="stExpander"] {
    border-radius: 10px;
}
</style>
""", unsafe_allow_html=True)


# ============================================================
# 2. SESSION STATE
# ============================================================

if "plm_data" not in st.session_state:
    st.session_state.plm_data = {}

if "erp_data" not in st.session_state:
    st.session_state.erp_data = {}

if "plm_filename" not in st.session_state:
    st.session_state.plm_filename = ""

if "erp_filename" not in st.session_state:
    st.session_state.erp_filename = ""

if "saved_reports" not in st.session_state:
    st.session_state.saved_reports = []


# ============================================================
# 3. GENERAL HELPER FUNCTIONS
# ============================================================

def clean_dataframe(df):
    """Remove empty columns and normalize column names."""
    if df is None:
        return pd.DataFrame()

    df = df.copy()
    df = df.dropna(axis=1, how="all")

    df.columns = [
        str(c).strip() for c in df.columns
    ]

    df = df.loc[
        :,
        ~pd.Index(df.columns).str.lower().str.startswith("unnamed")
    ]

    return df.reset_index(drop=True)


def normalize_name(value):
    return re.sub(
        r"[^a-z0-9]",
        "",
        str(value).lower()
    )


def find_column(df, candidates):
    """Find a column using flexible column-name matching."""
    if df is None or df.empty:
        return None

    normalized = {
        normalize_name(c): c
        for c in df.columns
    }

    for candidate in candidates:
        key = normalize_name(candidate)
        if key in normalized:
            return normalized[key]

    for candidate in candidates:
        key = normalize_name(candidate)
        for existing_key, original in normalized.items():
            if key and key in existing_key:
                return original

    return None


def get_series(df, candidates, default=None):
    """Return a source column or a default series."""
    column = find_column(df, candidates)

    if column:
        return df[column]

    return pd.Series(
        [default] * len(df),
        index=df.index
    )


def numeric_series(series):
    return pd.to_numeric(
        series,
        errors="coerce"
    ).fillna(0)


def safe_date(series):
    return pd.to_datetime(
        series,
        errors="coerce"
    )


def safe_text(series):
    return series.fillna("").astype(str).str.strip()


def empty_frame():
    return pd.DataFrame()


def show_table(df, title):
    st.markdown(f"#### {title}")

    if df is None or df.empty:
        st.info("No records available for this analysis.")
        return

    display_df = df.copy()

    for col in display_df.columns:
        if display_df[col].dtype == "object":
            display_df[col] = display_df[col].fillna("").astype(str)

    st.dataframe(
        display_df,
        width="stretch",
        hide_index=True
    )


def show_chart(df, status_col, title):
    st.markdown(f"#### {title}")

    if df is None or df.empty or status_col not in df.columns:
        st.info("Chart unavailable. Required status data was not found.")
        return

    counts = (
        df[status_col]
        .fillna("Data Missing")
        .astype(str)
        .value_counts()
        .reset_index()
    )

    counts.columns = ["Status", "Records"]

    color_map = {
        "Mismatch": RED,
        "Stockout Risk": RED,
        "Shortage": RED,
        "Critical Shortage": "#7F0000",
        "Delayed": RED,
        "Critical Delay": "#7F0000",
        "Overdue": RED,
        "High Risk": RED,
        "Review Required": AMBER,
        "Medium Risk": AMBER,
        "Open": AMBER,
        "Not Started": AMBER,
        "Change Detected": AMBER,
        "Covered": GREEN,
        "Matched": GREEN,
        "Healthy": GREEN,
        "On Track": GREEN,
        "No Change": GREEN,
        "Data Missing": GREY,
        "Date Missing": GREY
    }

    fig = px.bar(
        counts,
        x="Status",
        y="Records",
        color="Status",
        color_discrete_map=color_map,
        text="Records",
        title=title
    )

    fig.update_layout(
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(t=45, b=15, l=10, r=10),
        xaxis_title="",
        yaxis_title="Number of Records"
    )

    st.plotly_chart(fig, width="stretch")


def metric(items):
    cols = st.columns(len(items))

    for col, item in zip(cols, items):
        label, value = item
        col.metric(label, value)


def _cell_status_style(value):
    text = str(value).lower()

    if any(x in text for x in [
        "critical", "high risk", "shortage",
        "mismatch", "delayed", "overdue",
        "stockout", "review required"
    ]):
        return "background-color:#FDE2E2;color:#941B1B;font-weight:bold"

    if any(x in text for x in [
        "medium", "open", "pending",
        "not started", "change detected"
    ]):
        return "background-color:#FFF1D6;color:#805000"

    if any(x in text for x in [
        "covered", "matched", "healthy",
        "on track", "no change"
    ]):
        return "background-color:#DFF3E5;color:#176B35"

    return ""


def read_workbook(uploaded_file):
    """Read every worksheet from an uploaded Excel workbook."""
    if uploaded_file is None:
        return {}

    try:
        uploaded_file.seek(0)
        sheets = pd.read_excel(
            uploaded_file,
            sheet_name=None
        )

        result = {}

        for name, df in sheets.items():
            result[str(name).strip()] = clean_dataframe(df)

        return result

    except Exception as error:
        st.error(f"Could not read workbook: {error}")
        return {}


def get_sheet(workbook, names):
    """Find a worksheet by its name or a close alias."""
    if not workbook:
        return pd.DataFrame()

    normalized = {
        normalize_name(name): df
        for name, df in workbook.items()
    }

    for name in names:
        key = normalize_name(name)

        if key in normalized:
            return normalized[key]

    for name in names:
        key = normalize_name(name)

        for existing, df in normalized.items():
            if key and (key in existing or existing in key):
                return df

    return pd.DataFrame()


def status_priority(status):
    text = str(status).lower()

    if "critical" in text:
        return "Critical"

    if any(x in text for x in [
        "shortage", "mismatch", "delayed",
        "overdue", "stockout", "high risk",
        "review required"
    ]):
        return "High"

    if any(x in text for x in [
        "medium", "open", "pending",
        "not started", "change detected"
    ]):
        return "Medium"

    if any(x in text for x in [
        "missing", "unknown", "unavailable"
    ]):
        return "Unclassified"

    return "Low"


# ============================================================
# 4. PLM AND ERP WORKBOOK PROCESSING
# ============================================================

def process_data(plm_workbook, erp_workbook):

    # ---------------- PLM DATA ----------------

    ebom = get_sheet(
        plm_workbook,
        ["EBOM", "Engineering BOM", "BOM", "EBOM_Items"]
    )

    eco_source = get_sheet(
        plm_workbook,
        ["ECO_Impact", "ECO", "Engineering_Changes", "Change_Orders"]
    )

    # ---------------- ERP DATA ----------------

    erp_bom = get_sheet(
        erp_workbook,
        ["BOM_Items", "BOM", "MBOM", "Manufacturing BOM"]
    )

    inventory_source = get_sheet(
        erp_workbook,
        ["Inventory", "Stock", "Bin", "ERP_Inventory"]
    )

    mrp_source = get_sheet(
        erp_workbook,
        ["MRP", "Material_Requirements_Planning", "Material Requirements"]
    )

    purchase_source = get_sheet(
        erp_workbook,
        ["Purchase_Orders", "Purchase Orders", "PO", "PO_Items"]
    )

    supplier_source = get_sheet(
        erp_workbook,
        ["Supplier_Performance", "Suppliers", "Supplier", "Supplier_Master"]
    )

    production_source = get_sheet(
        erp_workbook,
        ["Work_Orders", "Production_Orders", "Work Orders", "Production"]
    )

    # ========================================================
    # 4A. EBOM–MBOM MATCHING
    # ========================================================

    bom = pd.DataFrame()

    if not ebom.empty and not erp_bom.empty:

        plm_part = find_column(
            ebom,
            ["Child Part Number", "Component_ID", "Part Number",
             "item_code", "Component"]
        )

        erp_part = find_column(
            erp_bom,
            ["item_code", "Child Part Number",
             "Component_ID", "Part Number", "Component"]
        )

        if plm_part and erp_part:

            plm_temp = ebom.copy()
            erp_temp = erp_bom.copy()

            plm_temp["_key"] = safe_text(
                plm_temp[plm_part]
            ).str.upper()

            erp_temp["_key"] = safe_text(
                erp_temp[erp_part]
            ).str.upper()

            bom = pd.merge(
                plm_temp,
                erp_temp,
                on="_key",
                how="outer",
                suffixes=("_PLM", "_ERP"),
                indicator=True
            )

            bom["Component"] = bom["_key"]

            plm_qty = find_column(
                bom,
                ["Quantity_PLМ", "Quantity_PLM",
                 "Quantity_x", "Quantity"]
            )

            erp_qty = find_column(
                bom,
                ["Quantity_ERP", "Quantity_y",
                 "Qty", "qty"]
            )

            if plm_qty and erp_qty:
                q1 = numeric_series(bom[plm_qty])
                q2 = numeric_series(bom[erp_qty])

                bom["PLM_Quantity"] = q1
                bom["ERP_Quantity"] = q2

                bom["BOM_Status"] = "Matched"

                bom.loc[
                    bom["_merge"] != "both",
                    "BOM_Status"
                ] = "Mismatch"

                bom.loc[
                    (bom["_merge"] == "both") & (q1 != q2),
                    "BOM_Status"
                ] = "Mismatch"

            else:
                bom["BOM_Status"] = "Matched"

                bom.loc[
                    bom["_merge"] != "both",
                    "BOM_Status"
                ] = "Mismatch"

            bom = bom.drop(columns=["_merge"], errors="ignore")

    # ========================================================
    # 4B. INVENTORY RISK
    # ========================================================

    inventory = inventory_source.copy()

    if not inventory.empty:

        stock_col = find_column(
            inventory,
            ["actual_qty", "Available Stock",
             "Available_Qty", "Stock_Qty", "Quantity"]
        )

        incoming_col = find_column(
            inventory,
            ["Incoming_Qty", "Incoming Stock",
             "Ordered_Qty", "Pending_PO_Qty"]
        )

        if stock_col:
            inventory["Available_Qty"] = numeric_series(
                inventory[stock_col]
            )

            incoming = (
                numeric_series(inventory[incoming_col])
                if incoming_col else 0
            )

            inventory["Projected_Stock"] = (
                inventory["Available_Qty"] + incoming
            )

            inventory["Inventory_Risk"] = "Healthy"

            inventory.loc[
                inventory["Projected_Stock"] <= 0,
                "Inventory_Risk"
            ] = "Stockout Risk"

        else:
            inventory["Inventory_Risk"] = "Data Missing"

    # ========================================================
    # 4C. MRP ANALYSIS
    # ========================================================

    mrp = mrp_source.copy()

    if not mrp.empty:

        required_col = find_column(
            mrp,
            ["Required_Qty", "Required Quantity",
             "Demand_Qty", "Required"]
        )

        available_col = find_column(
            mrp,
            ["Available_Qty", "Available Quantity",
             "Available", "actual_qty"]
        )

        incoming_col = find_column(
            mrp,
            ["Incoming_Qty", "Incoming Supply",
             "PO_Qty", "Ordered_Qty"]
        )

        if required_col and available_col:

            required = numeric_series(mrp[required_col])
            available = numeric_series(mrp[available_col])

            incoming = (
                numeric_series(mrp[incoming_col])
                if incoming_col else 0
            )

            mrp["Required_Qty_Calc"] = required
            mrp["Available_Qty_Calc"] = available
            mrp["Incoming_Qty_Calc"] = incoming

            mrp["Shortage_Qty"] = (
                required - available - incoming
            ).clip(lower=0)

            mrp["MRP_Status"] = "Covered"

            mrp.loc[
                mrp["Shortage_Qty"] > 0,
                "MRP_Status"
            ] = "Shortage"

            mrp.loc[
                mrp["Shortage_Qty"] > required * 0.5,
                "MRP_Status"
            ] = "Critical Shortage"

        else:
            mrp["MRP_Status"] = "Data Missing"
            mrp["Shortage_Qty"] = 0

    # ========================================================
    # 4D. PURCHASE ORDER DELIVERY RISK
    # ========================================================

    purchase = purchase_source.copy()

    if not purchase.empty:

        date_col = find_column(
            purchase,
            ["schedule_date", "Expected_Date",
             "Delivery_Date", "Required_Date"]
        )

        status_col = find_column(
            purchase,
            ["status", "Status", "PO_Status",
             "Workflow_State"]
        )

        purchase["Delivery_Risk"] = "Date Missing"

        if date_col:

            dates = safe_date(purchase[date_col])
            today = pd.Timestamp.today().normalize()

            purchase["Expected_Delivery_Date"] = dates

            purchase["Delivery_Risk"] = "On Track"

            overdue = dates.notna() & (dates < today)

            purchase.loc[
                overdue,
                "Delivery_Risk"
            ] = "Overdue"

            if status_col:
                status_text = safe_text(
                    purchase[status_col]
                ).str.lower()

                closed = status_text.str.contains(
                    "completed|received|closed|cancelled",
                    na=False
                )

                purchase.loc[
                    closed,
                    "Delivery_Risk"
                ] = "On Track"

                open_orders = status_text.str.contains(
                    "open|pending|submitted|ordered",
                    na=False
                )

                purchase.loc[
                    open_orders & dates.notna() & (dates >= today),
                    "Delivery_Risk"
                ] = "Open"

        else:
            purchase["Delivery_Risk"] = "Date Missing"

    # ========================================================
    # 4E. ECO IMPACT
    # ========================================================

    eco = eco_source.copy()

    if not eco.empty:

        change_col = find_column(
            eco,
            ["ECO_Impact", "Change_Status",
             "ECO_Status", "Status", "Impact"]
        )

        if change_col:
            values = safe_text(eco[change_col]).str.lower()

            eco["ECO_Impact"] = "Change Detected"

            eco.loc[
                values.str.contains(
                    "review|required|pending|impact",
                    na=False
                ),
                "ECO_Impact"
            ] = "Review Required"

            eco.loc[
                values.str.contains(
                    "no change|closed|completed|approved",
                    na=False
                ),
                "ECO_Impact"
            ] = "No Change"

        else:
            eco["ECO_Impact"] = "Data Missing"

    # ========================================================
    # 4F. SUPPLIER PERFORMANCE
    # ========================================================

    supplier = supplier_source.copy()

    if not supplier.empty:

        rate_col = find_column(
            supplier,
            ["on_time_delivery_rate",
             "On_Time_Rate", "On Time Delivery Rate",
             "Delivery_Performance", "On_Time_Percentage"]
        )

        if rate_col:

            rates = numeric_series(supplier[rate_col])

            # Convert decimal rates to percentage if applicable.
            if len(rates) and rates.max() <= 1:
                rates = rates * 100

            supplier["On_Time_Rate_Percent"] = rates

            supplier["Supplier_Risk"] = "Low Risk"

            supplier.loc[
                rates < 90,
                "Supplier_Risk"
            ] = "Medium Risk"

            supplier.loc[
                rates < 70,
                "Supplier_Risk"
            ] = "High Risk"

        else:
            supplier["Supplier_Risk"] = "Performance Data Missing"

    # ========================================================
    # 4G. PRODUCTION SCHEDULE RISK
    # ========================================================

    production = production_source.copy()

    if not production.empty:

        end_col = find_column(
            production,
            ["planned_end_date", "Planned_End_Date",
             "Expected_End_Date", "Due_Date"]
        )

        status_col = find_column(
            production,
            ["status", "Status", "Work_Order_Status",
             "Production_Status"]
        )

        production["Production_Risk"] = "Date Missing"

        if end_col:

            dates = safe_date(production[end_col])
            today = pd.Timestamp.today().normalize()

            production["Planned_End_Date_Calc"] = dates

            production["Production_Risk"] = "On Track"

            overdue = dates.notna() & (dates < today)

            production.loc[
                overdue,
                "Production_Risk"
            ] = "Delayed"

            if status_col:
                status_text = safe_text(
                    production[status_col]
                ).str.lower()

                completed = status_text.str.contains(
                    "completed|closed|finished",
                    na=False
                )

                production.loc[
                    completed,
                    "Production_Risk"
                ] = "On Track"

                not_started = status_text.str.contains(
                    "not started|pending|open",
                    na=False
                )

                production.loc[
                    not_started,
                    "Production_Risk"
                ] = "Not Started"

        else:
            production["Production_Risk"] = "Date Missing"

    return {
        "bom": bom,
        "inventory": inventory,
        "mrp": mrp,
        "purchase": purchase,
        "eco": eco,
        "supplier": supplier,
        "production": production
    }


# ============================================================
# 5. SIDEBAR AND NAVIGATION
# ============================================================

st.sidebar.markdown(
    '<div class="main-header">PLM–ERP</div>',
    unsafe_allow_html=True
)

st.sidebar.caption("INTELLIGENCE DASHBOARD")
st.sidebar.divider()

pages = [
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

page = st.sidebar.selectbox(
    "Navigation",
    pages
)

st.sidebar.divider()

st.sidebar.markdown("**Data Connection Status**")

plm_uploaded = bool(st.session_state.plm_data)
erp_uploaded = bool(st.session_state.erp_data)

st.sidebar.write(
    "🟢 PLM workbook connected"
    if plm_uploaded else
    "🔴 PLM workbook not uploaded"
)

st.sidebar.write(
    "🟢 ERP workbook connected"
    if erp_uploaded else
    "🔴 ERP workbook not uploaded"
)

st.sidebar.caption(
    "Developed by TEJESHWNI KALEKAR"
)


# ============================================================
# 6. UPLOAD PAGE
# ============================================================

if page == "Upload PLM & ERP Data":

    st.title("Upload PLM & ERP Data")

    st.write(
        "Upload the two Excel workbooks exported from "
        "3DEXPERIENCE PLM and ERPNext."
    )

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("1. PLM – 3DEXPERIENCE")

        plm_file = st.file_uploader(
            "Upload PLM Excel Workbook",
            type=["xlsx", "xls"],
            key="plm_upload"
        )

        if plm_file:
            st.session_state.plm_data = read_workbook(plm_file)
            st.session_state.plm_filename = plm_file.name

            st.success("PLM workbook uploaded.")

            for name, df in st.session_state.plm_data.items():
                st.write(f"**{name}** — {len(df)} records")

    with col2:
        st.subheader("2. ERP – ERPNext")

        erp_file = st.file_uploader(
            "Upload ERPNext Excel Workbook",
            type=["xlsx", "xls"],
            key="erp_upload"
        )

        if erp_file:
            st.session_state.erp_data = read_workbook(erp_file)
            st.session_state.erp_filename = erp_file.name

            st.success("ERPNext workbook uploaded.")

            for name, df in st.session_state.erp_data.items():
                st.write(f"**{name}** — {len(df)} records")

    st.divider()

    if st.button(
        "PROCESS PLM–ERP DATA",
        type="primary",
        width="stretch"
    ):

        if not st.session_state.plm_data:
            st.error("Please upload the PLM workbook.")

        elif not st.session_state.erp_data:
            st.error("Please upload the ERPNext workbook.")

        else:
            with st.spinner("Processing integrated PLM–ERP data..."):

                st.session_state.analysis = process_data(
                    st.session_state.plm_data,
                    st.session_state.erp_data
                )

                st.session_state.processed_at = datetime.now().strftime(
                    "%d-%m-%Y %H:%M:%S"
                )

            st.success("PLM–ERP data processing completed.")

            st.info(
                "Open Executive Dashboard to view the integrated "
                "analysis, charts, alerts and priority actions."
            )

    if st.session_state.plm_data or st.session_state.erp_data:
        st.divider()
        st.subheader("Uploaded Workbook Summary")

        for label, workbook in [
            ("PLM", st.session_state.plm_data),
            ("ERPNext", st.session_state.erp_data)
        ]:
            with st.expander(f"{label} worksheet details"):
                for name, df in workbook.items():
                    st.write(f"**{name}**")
                    st.write(
                        f"Rows: {len(df)} | Columns: {len(df.columns)}"
                    )


# ============================================================
# 7. LOAD PROCESSED ANALYSIS
# ============================================================

data = st.session_state.get("analysis")

if data is None and plm_uploaded and erp_uploaded:
    data = process_data(
        st.session_state.plm_data,
        st.session_state.erp_data
    )

    st.session_state.analysis = data

if data is not None:

    bom = data["bom"]
    inventory = data["inventory"]
    mrp = data["mrp"]
    purchase = data["purchase"]
    eco = data["eco"]
    supplier = data["supplier"]
    production = data["production"]

else:
    bom = pd.DataFrame()
    inventory = pd.DataFrame()
    mrp = pd.DataFrame()
    purchase = pd.DataFrame()
    eco = pd.DataFrame()
    supplier = pd.DataFrame()
    production = pd.DataFrame()


# ============================================================
# 8. EXECUTIVE DASHBOARD
# ============================================================

if page == "Executive Dashboard":

    st.title("Executive Dashboard")

    st.caption(
        "Integrated overview of engineering, inventory, "
        "material planning, procurement, supplier and production health."
    )

    if data is None:

        st.warning(
            "Upload and process the PLM and ERP workbooks first."
        )

        st.info(
            "Go to Upload PLM & ERP Data in the navigation menu."
        )

    else:

        st.caption(
            f"PLM: {st.session_state.plm_filename} | "
            f"ERP: {st.session_state.erp_filename}"
        )

        # ---------------- ALERT REGISTER ----------------

        alert_frames = []

        def add_alerts(
            frame,
            area,
            status_col,
            red_values,
            amber_values=None,
            id_candidates=None
        ):

            if frame is None or frame.empty:
                return

            if status_col not in frame.columns:
                return

            id_col = find_column(
                frame,
                id_candidates or [
                    "item_code",
                    "Component_ID",
                    "Child Part Number",
                    "name",
                    "work_order",
                    "po_no",
                    "supplier"
                ]
            )

            temp = pd.DataFrame()

            temp["Area"] = area

            if id_col:
                temp["Record"] = frame[id_col].astype(str)
            else:
                temp["Record"] = [
                    f"Record {i+1}" for i in range(len(frame))
                ]

            temp["Status"] = (
                frame[status_col]
                .fillna("Data Missing")
                .astype(str)
            )

            temp["Priority"] = temp["Status"].apply(status_priority)

            alert_frames.append(temp)

        add_alerts(
            bom, "BOM", "BOM_Status", ["Mismatch"]
        )

        add_alerts(
            inventory, "Inventory", "Inventory_Risk",
            ["Stockout Risk"], ["Data Missing"]
        )

        add_alerts(
            mrp, "MRP", "MRP_Status",
            ["Shortage", "Critical Shortage"]
        )

        add_alerts(
            purchase, "Purchase Orders", "Delivery_Risk",
            ["Delayed", "Critical Delay", "Overdue"],
            ["Open", "Date Missing"]
        )

        add_alerts(
            eco, "Engineering Change", "ECO_Impact",
            ["Review Required"],
            ["Change Detected", "Data Missing"]
        )

        add_alerts(
            supplier, "Supplier", "Supplier_Risk",
            ["High Risk"],
            ["Medium Risk", "Performance Data Missing"]
        )

        add_alerts(
            production, "Production", "Production_Risk",
            ["Delayed", "Material Shortage"],
            ["Not Started", "Date Missing"]
        )

        alerts = (
            pd.concat(alert_frames, ignore_index=True)
            if alert_frames
            else pd.DataFrame(
                columns=["Area", "Record", "Status", "Priority"]
            )
        )

        risk_count = int(
            alerts["Priority"].isin(["High", "Critical"]).sum()
        )

        medium_count = int(
            (alerts["Priority"] == "Medium").sum()
        )

        healthy_count = int(
            (alerts["Priority"] == "Low").sum()
        )

        total_records = len(alerts)

        # ---------------- KPI ROW ----------------

        st.subheader("Integrated Performance Indicators")

        k1, k2, k3, k4, k5 = st.columns(5)

        k1.metric(
            "Records Analysed",
            f"{total_records:,}"
        )

        k2.metric(
            "High / Critical Risks",
            f"{risk_count:,}",
            delta="Needs action" if risk_count else "No high risk",
            delta_color="inverse" if risk_count else "normal"
        )

        k3.metric(
            "Medium Priority",
            f"{medium_count:,}"
        )

        k4.metric(
            "Healthy / Normal",
            f"{healthy_count:,}"
        )

        risk_areas = (
            alerts.loc[
                alerts["Priority"].isin(["High", "Critical"]),
                "Area"
            ].nunique()
            if not alerts.empty else 0
        )

        k5.metric(
            "Risk Areas",
            f"{risk_areas}/7"
        )

        # ---------------- STATUS BANNER ----------------

        if risk_count:

            st.markdown(
                f"""
                <div style="
                background:#FDE8E7;
                border-left:7px solid {RED};
                padding:15px;
                border-radius:10px;
                color:#8F1717;
                margin:12px 0;">
                <b>⚠ ACTION REQUIRED</b><br>
                {risk_count} high or critical risk records
                detected in the integrated PLM–ERP data.
                Review the priority action queue below.
                </div>
                """,
                unsafe_allow_html=True
            )

        else:

            st.markdown(
                f"""
                <div style="
                background:#E4F5E9;
                border-left:7px solid {GREEN};
                padding:15px;
                border-radius:10px;
                color:#176B35;
                margin:12px 0;">
                <b>✓ ALL CLEAR</b><br>
                No high or critical risks were detected
                in the available mapped status records.
                </div>
                """,
                unsafe_allow_html=True
            )

        # ---------------- OPERATIONAL KPIs ----------------

        st.subheader("Operational Health at a Glance")

        operational = [
            (
                "BOM mismatches",
                int((bom["BOM_Status"] == "Mismatch").sum())
                if "BOM_Status" in bom.columns else None
            ),
            (
                "Inventory stockout",
                int((inventory["Inventory_Risk"] == "Stockout Risk").sum())
                if "Inventory_Risk" in inventory.columns else None
            ),
            (
                "MRP shortages",
                int(mrp["MRP_Status"].isin(
                    ["Shortage", "Critical Shortage"]
                ).sum())
                if "MRP_Status" in mrp.columns else None
            ),
            (
                "PO delivery delays",
                int(purchase["Delivery_Risk"].isin(
                    ["Delayed", "Critical Delay", "Overdue"]
                ).sum())
                if "Delivery_Risk" in purchase.columns else None
            ),
            (
                "Supplier high risk",
                int((supplier["Supplier_Risk"] == "High Risk").sum())
                if "Supplier_Risk" in supplier.columns else None
            ),
            (
                "Production delays",
                int(production["Production_Risk"].isin(
                    ["Delayed", "Material Shortage"]
                ).sum())
                if "Production_Risk" in production.columns else None
            )
        ]

        cols = st.columns(3)

        for i, (label, value) in enumerate(operational):

            with cols[i % 3]:

                if value is None:
                    st.info(f"{label}: Data unavailable")

                elif value > 0:

                    st.markdown(
                        f"""
                        <div style="
                        background:#FDE8E7;
                        border-left:5px solid {RED};
                        padding:12px;
                        border-radius:10px;
                        margin:4px 0 10px 0;
                        color:#8F1717;">
                        <b>{label}</b><br>
                        <span style="font-size:25px;font-weight:800">
                        {value}
                        </span> risk record(s)
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

                else:

                    st.markdown(
                        f"""
                        <div style="
                        background:#E4F5E9;
                        border-left:5px solid {GREEN};
                        padding:12px;
                        border-radius:10px;
                        margin:4px 0 10px 0;
                        color:#176B35;">
                        <b>{label}</b><br>
                        <span style="font-size:25px;font-weight:800">
                        0
                        </span> risk record(s)
                        </div>
                        """,
                        unsafe_allow_html=True
                    )

        # ---------------- PORTFOLIO CHARTS ----------------

        st.divider()

        st.subheader("Integrated Risk & Performance Overview")

        ch1, ch2 = st.columns([1, 1.35])

        color_map = {
            "Critical": "#7F0000",
            "High": RED,
            "Medium": AMBER,
            "Low": GREEN,
            "Unclassified": GREY
        }

        with ch1:

            if not alerts.empty:

                priority_counts = (
                    alerts["Priority"]
                    .value_counts()
                    .reindex(
                        ["Critical", "High", "Medium", "Low", "Unclassified"],
                        fill_value=0
                    )
                    .reset_index()
                )

                priority_counts.columns = [
                    "Priority", "Records"
                ]

                fig = px.pie(
                    priority_counts,
                    names="Priority",
                    values="Records",
                    hole=0.62,
                    color="Priority",
                    color_discrete_map=color_map,
                    title="Priority Distribution"
                )

                fig.update_traces(
                    textposition="inside",
                    textinfo="percent+label"
                )

                st.plotly_chart(fig, width="stretch")

            else:
                st.info("Priority chart unavailable.")

        with ch2:

            if not alerts.empty:

                area_counts = (
                    alerts.groupby(["Area", "Priority"])
                    .size()
                    .reset_index(name="Records")
                )

                fig = px.bar(
                    area_counts,
                    x="Area",
                    y="Records",
                    color="Priority",
                    barmode="stack",
                    color_discrete_map=color_map,
                    title="Risk and Healthy Records by Functional Area"
                )

                fig.update_layout(
                    xaxis_title="",
                    yaxis_title="Records"
                )

                st.plotly_chart(fig, width="stretch")

            else:
                st.info("Area comparison unavailable.")

        # ---------------- SEVEN MODULE CHARTS ----------------

        st.divider()

        st.subheader("PLM–ERP Intelligence Modules")

        c1, c2 = st.columns(2)

        with c1:
            show_chart(
                bom, "BOM_Status",
                "1. EBOM–MBOM Matching"
            )

        with c2:
            show_chart(
                inventory, "Inventory_Risk",
                "2. Inventory Stock Position"
            )

        c3, c4 = st.columns(2)

        with c3:
            show_chart(
                mrp, "MRP_Status",
                "3. MRP Material Shortages"
            )

        with c4:
            show_chart(
                purchase, "Delivery_Risk",
                "4. Purchase Order Delivery Risk"
            )

        c5, c6 = st.columns(2)

        with c5:
            show_chart(
                eco, "ECO_Impact",
                "5. Engineering Change Impact"
            )

        with c6:
            show_chart(
                supplier, "Supplier_Risk",
                "6. Supplier Performance"
            )

        show_chart(
            production, "Production_Risk",
            "7. Production Schedule Risk"
        )

        # ---------------- PRIORITY QUEUE ----------------

        st.divider()

        st.subheader("Priority Action Queue")

        if alerts.empty:

            st.info("No mapped status records are available.")

        else:

            priority_order = pd.Categorical(
                alerts["Priority"],
                categories=[
                    "Critical", "High", "Medium",
                    "Low", "Unclassified"
                ],
                ordered=True
            )

            priority_view = (
                alerts.assign(_sort=priority_order)
                .sort_values("_sort")
                .drop(columns="_sort")
            )

            priority_view = priority_view[
                priority_view["Priority"].isin(
                    ["Critical", "High", "Medium"]
                )
            ].head(100)

            if priority_view.empty:

                st.success(
                    "No critical, high or medium priority actions are flagged."
                )

            else:

                st.dataframe(
                    priority_view.style.map(_cell_status_style),
                    width="stretch",
                    hide_index=True
                )

                st.caption(
                    "Priorities are derived from available status fields. "
                    "Missing values are not treated as healthy."
                )

        # ---------------- DETAILED SOURCE TABLES ----------------

        st.divider()

        st.subheader("Detailed Analysis Records")

        with st.expander("BOM Comparison"):
            show_table(bom, "EBOM–MBOM")

        with st.expander("Inventory Details"):
            show_table(inventory, "Inventory")

        with st.expander("MRP Details"):
            show_table(mrp, "MRP")

        with st.expander("Purchase Order Details"):
            show_table(purchase, "Purchase Orders")

        with st.expander("ECO Impact Details"):
            show_table(eco, "ECO Impact")

        with st.expander("Supplier Details"):
            show_table(supplier, "Supplier Performance")

        with st.expander("Production Details"):
            show_table(production, "Production")


# ============================================================
# 9. INDIVIDUAL ANALYSIS PAGES
# ============================================================

elif page in [
    "BOM Comparison",
    "Inventory Risk",
    "MRP Analysis",
    "Purchase Order Risk",
    "ECO Impact",
    "Supplier Performance",
    "Production Risk"
]:

    if data is None:

        st.warning("Upload and process both workbooks first.")

    elif page == "BOM Comparison":

        st.title("EBOM–MBOM Comparison")

        show_table(bom, "Engineering and Manufacturing BOM")

        show_chart(
            bom, "BOM_Status", "BOM Matching Status"
        )

        if not bom.empty and "BOM_Status" in bom.columns:

            metric([
                ("Total Components", len(bom)),
                (
                    "Matched",
                    int((bom["BOM_Status"] == "Matched").sum())
                ),
                (
                    "Mismatched",
                    int((bom["BOM_Status"] == "Mismatch").sum())
                )
            ])

    elif page == "Inventory Risk":

        st.title("Inventory Risk Analysis")

        show_table(inventory, "Inventory Risk Details")

        show_chart(
            inventory, "Inventory_Risk",
            "Inventory Stock Position"
        )

        st.caption(
            "Stockout risk is based on non-positive projected stock. "
            "No reorder or safety-stock threshold is invented."
        )

    elif page == "MRP Analysis":

        st.title("Material Requirements Planning")

        show_table(mrp, "MRP Material Requirements")

        if not mrp.empty:

            if "Shortage_Qty" in mrp.columns:

                metric([
                    (
                        "Total Shortage Quantity",
                        round(mrp["Shortage_Qty"].sum(), 2)
                    ),
                    (
                        "Shortage Records",
                        int(mrp["MRP_Status"].isin(
                            ["Shortage", "Critical Shortage"]
                        ).sum())
                    ),
                    (
                        "Covered Records",
                        int((mrp["MRP_Status"] == "Covered").sum())
                    )
                ])

            show_chart(
                mrp, "MRP_Status", "MRP Material Status"
            )

    elif page == "Purchase Order Risk":

        st.title("Purchase Order Delivery Risk")

        show_table(purchase, "Purchase Order Details")

        show_chart(
            purchase, "Delivery_Risk",
            "Purchase Order Delivery Status"
        )

    elif page == "ECO Impact":

        st.title("Engineering Change Impact Analysis")

        show_table(eco, "Engineering Change Impact")

        show_chart(
            eco, "ECO_Impact",
            "Engineering Change Status"
        )

    elif page == "Supplier Performance":

        st.title("Supplier Performance Analysis")

        show_table(supplier, "Supplier Performance Details")

        show_chart(
            supplier, "Supplier_Risk",
            "Supplier Risk Classification"
        )

        st.caption(
            "Configured thresholds: below 70% = High Risk; "
            "70% to below 90% = Medium Risk; "
            "90% and above = Low Risk."
        )

    elif page == "Production Risk":

        st.title("Production Schedule Risk")

        show_table(production, "Production Schedule Details")

        show_chart(
            production, "Production_Risk",
            "Production Schedule Status"
        )


# ============================================================
# 10. DATA EXPLORER
# ============================================================

elif page == "Data Explorer":

    st.title("Data Explorer")

    if not st.session_state.plm_data and not st.session_state.erp_data:

        st.warning("Upload PLM and ERP workbooks first.")

    else:

        source = st.radio(
            "Select Data Source",
            ["PLM", "ERPNext"],
            horizontal=True
        )

        workbook = (
            st.session_state.plm_data
            if source == "PLM"
            else st.session_state.erp_data
        )

        if workbook:

            sheet_name = st.selectbox(
                "Select Worksheet",
                list(workbook.keys())
            )

            selected_df = workbook[sheet_name]

            st.subheader(sheet_name)

            metric([
                ("Rows", len(selected_df)),
                ("Columns", len(selected_df.columns)),
                (
                    "Missing Cells",
                    int(selected_df.isna().sum().sum())
                )
            ])

            show_table(selected_df, "Source Workbook Records")

            csv_data = selected_df.to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "Download Worksheet as CSV",
                data=csv_data,
                file_name=f"{sheet_name}.csv",
                mime="text/csv"
            )

        else:
            st.info(f"No {source} workbook uploaded.")


# ============================================================
# 11. SAVED REPORTS AND HISTORY
# ============================================================

elif page == "Saved Reports & History":

    st.title("Saved Reports & History")

    if data is None:

        st.warning("Upload and process workbooks first.")

    else:

        st.write(
            "Save a snapshot of the current dashboard analysis."
        )

        if st.button(
            "SAVE CURRENT ANALYSIS",
            type="primary"
        ):

            snapshot = {
                "Date": datetime.now().strftime(
                    "%d-%m-%Y %H:%M:%S"
                ),
                "PLM Workbook": st.session_state.plm_filename,
                "ERP Workbook": st.session_state.erp_filename,
                "BOM Records": len(bom),
                "Inventory Records": len(inventory),
                "MRP Records": len(mrp),
                "Purchase Records": len(purchase),
                "ECO Records": len(eco),
                "Supplier Records": len(supplier),
                "Production Records": len(production)
            }

            st.session_state.saved_reports.append(snapshot)

            st.success("Current analysis snapshot saved.")

        st.divider()

        st.subheader("Saved Analysis History")

        if st.session_state.saved_reports:

            history = pd.DataFrame(
                st.session_state.saved_reports
            )

            show_table(history, "Saved Reports")

            csv_data = history.to_csv(
                index=False
            ).encode("utf-8")

            st.download_button(
                "Download Saved Report History",
                data=csv_data,
                file_name="PLM_ERP_Report_History.csv",
                mime="text/csv"
            )

            if st.button("CLEAR SESSION HISTORY"):

                st.session_state.saved_reports = []

                st.rerun()

        else:

            st.info(
                "No saved reports yet. "
                "Click Save Current Analysis to create a snapshot."
            )


# ============================================================
# 12. FOOTER
# ============================================================

st.divider()

st.markdown(
    """
    <div style="text-align:center;color:#7B8794;padding:10px;">
    <b>PLM–ERP Intelligence Dashboard</b><br>
    Developed by TEJESHWNI KALEKAR
    </div>
    """,
    unsafe_allow_html=True
)
