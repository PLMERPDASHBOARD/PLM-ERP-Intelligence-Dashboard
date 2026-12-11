
import streamlit as st
import pandas as pd
import plotly.express as px
import hashlib
import io
import re
from datetime import date, datetime

# ============================================================
# PLM–ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWNI KALEKAR
# ============================================================

st.set_page_config(
    page_title="PLM–ERP Intelligence Dashboard",
    page_icon="⚙️",
    layout="wide"
)

# ============================================================
# SESSION STATE
# ============================================================

DEFAULTS = {
    "plm_sheets": None,
    "erp_sheets": None,
    "plm_filename": "",
    "erp_filename": "",
    "fingerprint": ""
}

for key, value in DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ============================================================
# STYLING
# ============================================================

st.markdown("""
<style>
.main {
    background-color: #f5f7fb;
}
.block-container {
    padding-top: 1.5rem;
}
[data-testid="stMetric"] {
    background: white;
    padding: 15px;
    border-radius: 10px;
    border: 1px solid #e5e7eb;
}
.footer {
    text-align: center;
    color: #64748b;
    padding: 20px;
    margin-top: 30px;
    border-top: 1px solid #ddd;
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# COLUMN NORMALIZATION
# ============================================================

def clean_name(value):
    value = str(value).strip().lower()
    return re.sub(r"[^a-z0-9]", "", value)


def find_column(df, aliases):
    if df is None or df.empty:
        return None

    lookup = {
        clean_name(col): col
        for col in df.columns
    }

    for alias in aliases:
        key = clean_name(alias)
        if key in lookup:
            return lookup[key]

    return None


def numeric(series):
    return pd.to_numeric(series, errors="coerce").fillna(0)


def safe_date(series):
    return pd.to_datetime(series, errors="coerce")


ID_ALIASES = [
    "Component_ID", "Component ID", "Item_ID",
    "Item Code", "item_code", "Part_Number",
    "Part Number", "Child Part Number",
    "Child_Part_Number", "Material_ID",
    "Material Code", "Component",
    "Item", "Product_Code", "Item_Code"
]

QTY_ALIASES = [
    "Quantity", "Qty", "BOM_Qty",
    "Component_Qty", "Required_Qty",
    "Required Quantity", "Item_Qty",
    "qty", "quantity"
]

STOCK_ALIASES = [
    "Available_Stock", "Stock_Qty",
    "Quantity_On_Hand", "Current_Stock",
    "Available_Qty", "Stock",
    "actual_qty", "Actual Qty",
    "Projected_Qty", "Projected Qty",
    "On_Hand_Qty", "Actual_Stock"
]

REQUIRED_ALIASES = [
    "Required_Qty", "Requirement_Qty",
    "Demand_Qty", "Total_Requirement",
    "Gross_Requirement", "Planned_Qty",
    "Required_Quantity", "Net_Requirement",
    "qty", "Quantity"
]

AVAILABLE_ALIASES = [
    "Available_Qty", "Available_Stock",
    "Stock_Qty", "On_Hand_Qty",
    "Current_Stock", "actual_qty",
    "Projected_Qty", "Projected Qty"
]

DATE_ALIASES = [
    "Planned_Completion_Date", "Due_Date",
    "Required_Date", "Scheduled_Date",
    "Delivery_Date", "schedule_date",
    "Expected_Delivery_Date", "planned_end_date",
    "Expected_Date", "Promise_Date"
]

# ============================================================
# WORKBOOK READER
# ============================================================

def read_workbook(uploaded_file):
    if uploaded_file is None:
        return {}

    content = uploaded_file.getvalue()
    workbook = pd.ExcelFile(io.BytesIO(content))

    sheets = {}

    for sheet_name in workbook.sheet_names:
        df = pd.read_excel(
            io.BytesIO(content),
            sheet_name=sheet_name
        )

        df.columns = [
            str(col).strip()
            for col in df.columns
        ]

        df = df.dropna(how="all")
        sheets[sheet_name] = df

    return sheets


# ============================================================
# SHEET DETECTION
# ============================================================

def select_sheet(sheets, keywords, aliases=None):
    if not sheets:
        return pd.DataFrame()

    aliases = aliases or []

    # First preference: sheet name
    for sheet_name, df in sheets.items():
        name = clean_name(sheet_name)

        if any(clean_name(word) in name for word in keywords):
            return df.copy()

    # Second preference: required columns
    for sheet_name, df in sheets.items():
        if find_column(df, aliases):
            return df.copy()

    return pd.DataFrame()


def select_bom_sheets(sheets, keywords):
    selected = []

    for sheet_name, df in sheets.items():
        name = clean_name(sheet_name)

        if any(clean_name(word) in name for word in keywords):
            if find_column(df, ID_ALIASES) and find_column(df, QTY_ALIASES):
                copy = df.copy()
                copy["_Source_Sheet"] = sheet_name
                selected.append(copy)

    if selected:
        return pd.concat(selected, ignore_index=True)

    return select_sheet(sheets, keywords, ID_ALIASES)


# ============================================================
# STANDARDIZE BOM
# ============================================================

def standardize_bom(df, source):
    if df is None or df.empty:
        return pd.DataFrame()

    id_col = find_column(df, ID_ALIASES)
    qty_col = find_column(df, QTY_ALIASES)

    if id_col is None or qty_col is None:
        return pd.DataFrame()

    result = pd.DataFrame()

    result["Component_ID"] = (
        df[id_col].astype(str).str.strip()
    )

    result["Quantity"] = numeric(df[qty_col])

    revision_col = find_column(
        df,
        ["Revision", "Revision_ID", "Rev", "Version"]
    )

    if revision_col:
        result["Revision"] = df[revision_col].astype(str)
    else:
        result["Revision"] = "Not specified"

    result["Source"] = source

    result = result[
        result["Component_ID"].notna()
        & (result["Component_ID"] != "")
        & (result["Component_ID"].str.lower() != "nan")
    ]

    return result


# ============================================================
# BOM ANALYSIS
# ============================================================

def analyze_bom(plm_sheets, erp_sheets):
    plm_raw = select_bom_sheets(
        plm_sheets,
        ["ebom", "engineeringbom", "engineeringbill", "bomrevision"]
    )

    erp_raw = select_bom_sheets(
        erp_sheets,
        ["mbom", "manufacturingbom", "manufacturingbill", "bomitems"]
    )

    plm = standardize_bom(plm_raw, "PLM")
    erp = standardize_bom(erp_raw, "ERP")

    if plm.empty or erp.empty:
        return pd.DataFrame()

    # Prefer latest revision when revision information is available.
    # Rev B is preferred over Rev A for the supplied example.
    if "Revision" in plm.columns:
        plm["Revision_Sort"] = (
            plm["Revision"].astype(str)
            .str.extract(r"([A-Za-z0-9]+)", expand=False)
            .fillna("")
        )

        revisions = plm["Revision_Sort"].unique().tolist()

        if len(revisions) > 1:
            latest = sorted(revisions)[-1]
            latest_rows = plm[
                plm["Revision_Sort"] == latest
            ]

            if not latest_rows.empty:
                plm = latest_rows

    plm_group = (
        plm.groupby("Component_ID", as_index=False)["Quantity"]
        .sum()
        .rename(columns={"Quantity": "PLM_EBOM_Qty"})
    )

    erp_group = (
        erp.groupby("Component_ID", as_index=False)["Quantity"]
        .sum()
        .rename(columns={"Quantity": "ERP_MBOM_Qty"})
    )

    result = pd.merge(
        plm_group,
        erp_group,
        on="Component_ID",
        how="outer"
    )

    result[["PLM_EBOM_Qty", "ERP_MBOM_Qty"]] = (
        result[["PLM_EBOM_Qty", "ERP_MBOM_Qty"]].fillna(0)
    )

    result["Quantity_Difference"] = (
        result["ERP_MBOM_Qty"] - result["PLM_EBOM_Qty"]
    )

    result["BOM_Status"] = result.apply(
        lambda row: "Matched"
        if row["Quantity_Difference"] == 0
        else "Mismatch",
        axis=1
    )

    return result


# ============================================================
# INVENTORY ANALYSIS
# ============================================================

def analyze_inventory(erp_sheets):
    df = select_sheet(
        erp_sheets,
        ["inventory", "stock", "warehouse", "bin"],
        STOCK_ALIASES
    )

    if df.empty:
        return pd.DataFrame()

    id_col = find_column(df, ID_ALIASES)
    stock_col = find_column(df, STOCK_ALIASES)

    if stock_col is None:
        return pd.DataFrame()

    result = pd.DataFrame()

    result["Component_ID"] = (
        df[id_col].astype(str)
        if id_col else df.index.astype(str)
    )

    result["Available_Stock"] = numeric(df[stock_col])

    reserved_col = find_column(
        df,
        ["Reserved_Qty", "Reserved_Stock", "reserved_qty"]
    )

    if reserved_col:
        result["Reserved_Qty"] = numeric(df[reserved_col])
    else:
        result["Reserved_Qty"] = 0

    ordered_col = find_column(
        df,
        ["Ordered_Qty", "Open_PO_Qty", "ordered_qty"]
    )

    if ordered_col:
        result["Open_PO_Qty"] = numeric(df[ordered_col])
    else:
        result["Open_PO_Qty"] = 0

    result["Projected_Stock"] = (
        result["Available_Stock"]
        - result["Reserved_Qty"]
        + result["Open_PO_Qty"]
    )

    reorder_col = find_column(
        df,
        ["Reorder_Level", "Safety_Stock", "Minimum_Stock"]
    )

    if reorder_col:
        result["Reorder_Level"] = numeric(df[reorder_col])
        result["Inventory_Risk"] = result.apply(
            lambda r: "Stockout Risk"
            if r["Projected_Stock"] <= 0
            else (
                "Below Reorder Level"
                if r["Projected_Stock"] < r["Reorder_Level"]
                else "Healthy"
            ),
            axis=1
        )
    else:
        result["Reorder_Level"] = None
        result["Inventory_Risk"] = result[
            "Projected_Stock"
        ].apply(
            lambda x: "Stockout Risk"
            if x <= 0 else "Stock Available"
        )

    return result


# ============================================================
# MRP ANALYSIS
# ============================================================

def analyze_mrp(erp_sheets):
    df = select_sheet(
        erp_sheets,
        ["mrp", "materialrequirement", "planning"],
        REQUIRED_ALIASES
    )

    if df.empty:
        return pd.DataFrame()

    id_col = find_column(df, ID_ALIASES)
    required_col = find_column(df, REQUIRED_ALIASES)
    available_col = find_column(df, AVAILABLE_ALIASES)

    if required_col is None or available_col is None:
        return pd.DataFrame()

    result = pd.DataFrame()

    result["Component_ID"] = (
        df[id_col].astype(str)
        if id_col else df.index.astype(str)
    )

    result["Required_Qty"] = numeric(df[required_col])
    result["Available_Qty"] = numeric(df[available_col])

    result["Shortage_Qty"] = (
        result["Required_Qty"] - result["Available_Qty"]
    ).clip(lower=0)

    result["Material_Coverage_Percent"] = (
        result["Available_Qty"]
        / result["Required_Qty"].replace(0, pd.NA)
    ) * 100

    result["Material_Coverage_Percent"] = (
        result["Material_Coverage_Percent"].fillna(100)
    )

    result["MRP_Status"] = result["Shortage_Qty"].apply(
        lambda x: "Critical Shortage"
        if x > 0 else "Covered"
    )

    return result


# ============================================================
# PURCHASE ORDER ANALYSIS
# ============================================================

def analyze_purchase(erp_sheets):
    df = select_sheet(
        erp_sheets,
        ["purchaseorder", "purchaseorders", "poitems", "purchase"],
        DATE_ALIASES
    )

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    due_col = find_column(df, DATE_ALIASES)

    if due_col is None:
        return pd.DataFrame()

    result["Expected_Date"] = safe_date(df[due_col])

    actual_col = find_column(
        df,
        [
            "Actual_Delivery_Date",
            "Received_Date",
            "Actual_Date",
            "Receipt_Date"
        ]
    )

    status_col = find_column(df, ["Status", "PO_Status"])

    today = pd.Timestamp(date.today())

    if actual_col:
        result["Actual_Date"] = safe_date(df[actual_col])
    else:
        result["Actual_Date"] = pd.NaT

    def delivery_status(row):
        if pd.notna(row["Actual_Date"]):
            if row["Actual_Date"] > row["Expected_Date"]:
                return "Delayed"
            return "Delivered On Time"

        if pd.notna(row["Expected_Date"]):
            if row["Expected_Date"] < today:
                return "Overdue"
            return "On Schedule"

        return "Date Missing"

    result["Delivery_Risk"] = result.apply(
        delivery_status,
        axis=1
    )

    if status_col:
        status_text = df[status_col].astype(str).str.lower()
        cancelled = status_text.str.contains(
            "cancel", na=False
        )
        result.loc[cancelled, "Delivery_Risk"] = "Cancelled"

    return result


# ============================================================
# ECO IMPACT ANALYSIS
# ============================================================

def analyze_eco(plm_sheets):
    df = select_sheet(
        plm_sheets,
        ["ecoimpact", "ecorecord", "engineeringchange", "changeorder", "eco"],
        ["ECO_ID", "Change_ID", "Old_Qty", "New_Qty"]
    )

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    old_col = find_column(
        df,
        ["Old_Qty", "Previous_Qty", "Old_Quantity", "From_Qty"]
    )

    new_col = find_column(
        df,
        ["New_Qty", "Updated_Qty", "New_Quantity", "To_Qty"]
    )

    if old_col and new_col:
        result["Old_Quantity"] = numeric(df[old_col])
        result["New_Quantity"] = numeric(df[new_col])

        result["Quantity_Change"] = (
            result["New_Quantity"] - result["Old_Quantity"]
        )

        result["ECO_Impact"] = result[
            "Quantity_Change"
        ].apply(
            lambda x: "Quantity Increased"
            if x > 0 else (
                "Quantity Reduced"
                if x < 0 else "No Quantity Change"
            )
        )
    else:
        status_col = find_column(
            df,
            ["ECO_Status", "Change_Status", "Status"]
        )

        if status_col:
            result["ECO_Impact"] = df[status_col].astype(str)
        else:
            result["ECO_Impact"] = "Impact details unavailable"

    return result


# ============================================================
# SUPPLIER PERFORMANCE
# ============================================================

def analyze_supplier(erp_sheets):
    df = select_sheet(
        erp_sheets,
        ["supplierperformance", "supplierdelivery", "vendorperformance"],
        [
            "On_Time_Delivery",
            "On_Time_Delivery_Rate",
            "OTD",
            "on_time_delivery_rate"
        ]
    )

    if df.empty:
        return pd.DataFrame()

    result = df.copy()

    rate_col = find_column(
        df,
        [
            "On_Time_Delivery",
            "On_Time_Delivery_Rate",
            "On_Time_Delivery_Percentage",
            "OTD",
            "on_time_delivery_rate",
            "On_Time_Percent"
        ]
    )

    if rate_col is None:
        return pd.DataFrame()

    result["On_Time_Percent"] = numeric(df[rate_col])

    result["Supplier_Risk"] = result[
        "On_Time_Percent"
    ].apply(
        lambda x: "High Risk"
        if x < 70 else (
            "Medium Risk"
            if x < 90 else "Low Risk"
        )
    )

    return result


# ============================================================
# PRODUCTION RISK
# ============================================================

def analyze_production(erp_sheets):
    df = select_sheet(
        erp_sheets,
        ["productionorders", "production", "workorders", "manufacturingorders"],
        DATE_ALIASES
    )

    if df.empty:
        return pd.DataFrame()

    due_col = find_column(
        df,
        [
            "planned_end_date",
            "Planned_Completion_Date",
            "Due_Date",
            "Expected_Completion_Date",
            "schedule_date"
        ]
    )

    if due_col is None:
        return pd.DataFrame()

    result = df.copy()

    result["Planned_Date"] = safe_date(df[due_col])

    actual_col = find_column(
        df,
        [
            "Actual_End_Date",
            "Actual_Completion_Date",
            "Completed_Date"
        ]
    )

    status_col = find_column(
        df,
        ["Status", "Production_Status", "Work_Order_Status"]
    )

    if actual_col:
        result["Actual_Date"] = safe_date(df[actual_col])
    else:
        result["Actual_Date"] = pd.NaT

    today = pd.Timestamp(date.today())

    def production_status(row):
        if pd.notna(row["Actual_Date"]):
            if row["Actual_Date"] > row["Planned_Date"]:
                return "Delayed"
            return "Completed On Time"

        if pd.notna(row["Planned_Date"]):
            if row["Planned_Date"] < today:
                return "Delayed"
            return "On Schedule"

        return "Date Missing"

    result["Production_Risk"] = result.apply(
        production_status,
        axis=1
    )

    if status_col:
        status_text = df[status_col].astype(str).str.lower()
        result.loc[
            status_text.str.contains("cancel", na=False),
            "Production_Risk"
        ] = "Cancelled"

    return result


# ============================================================
# BUILD ALL ANALYSIS RESULTS
# ============================================================

def build_results(plm_sheets, erp_sheets):
    return {
        "BOM": analyze_bom(plm_sheets, erp_sheets),
        "Inventory": analyze_inventory(erp_sheets),
        "MRP": analyze_mrp(erp_sheets),
        "Purchase": analyze_purchase(erp_sheets),
        "ECO": analyze_eco(plm_sheets),
        "Supplier": analyze_supplier(erp_sheets),
        "Production": analyze_production(erp_sheets)
    }


# ============================================================
# DISPLAY FUNCTIONS
# ============================================================

def metric(items):
    columns = st.columns(len(items))

    for column, item in zip(columns, items):
        label, value = item
        column.metric(label, value)


def show_table(df, title):
    st.subheader(title)

    if df is None or df.empty:
        st.warning(
            "No matching records detected. "
            "Check the workbook sheet name and column headings."
        )
    else:
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )


def show_chart(df, column, title):
    st.subheader(title)

    if df is None or df.empty or column not in df.columns:
        st.info(
            "Chart unavailable: matching data was not detected."
        )
        return

    chart_data = (
        df[column]
        .fillna("Not specified")
        .astype(str)
        .value_counts()
        .reset_index()
    )

    chart_data.columns = ["Category", "Records"]

    if chart_data.empty:
        st.info("No chart data available.")
        return

    fig = px.bar(
        chart_data,
        x="Category",
        y="Records",
        color="Category",
        text="Records",
        title=title
    )

    fig.update_layout(
        showlegend=False,
        xaxis_title="Category",
        yaxis_title="Number of Records"
    )

    st.plotly_chart(fig, use_container_width=True)


# ============================================================
# SIDEBAR NAVIGATION
# ============================================================

st.sidebar.title("⚙️ PLM–ERP Intelligence")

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
    "Data Explorer"
]

page = st.sidebar.radio(
    "Navigation",
    pages
)

st.sidebar.divider()
st.sidebar.caption(
    "Developed by TEJESHWNI KALEKAR"
)

# ============================================================
# HEADER
# ============================================================

st.title("PLM–ERP Intelligence Dashboard")

st.caption(
    "Integrated Product Lifecycle Management "
    "and Enterprise Resource Planning Analysis"
)

# ============================================================
# TWO WORKBOOK UPLOADS
# ============================================================

if page == "Upload PLM & ERP Data":

    st.header("Upload PLM and ERPNext Workbooks")

    st.info(
        "Upload one PLM Excel workbook and one ERPNext Excel workbook. "
        "Each workbook may contain multiple worksheets."
    )

    col1, col2 = st.columns(2)

    with col1:
        plm_file = st.file_uploader(
            "Upload PLM – 3DEXPERIENCE Export",
            type=["xlsx", "xls"],
            key="plm_upload"
        )

    with col2:
        erp_file = st.file_uploader(
            "Upload ERPNext Export",
            type=["xlsx", "xls"],
            key="erp_upload"
        )

    if plm_file is not None and erp_file is not None:

        st.success("Both workbooks are ready.")

        if st.button(
            "Process PLM and ERP Workbooks",
            type="primary",
            use_container_width=True
        ):

            try:
                pb = plm_file.getvalue()
                eb = erp_file.getvalue()

                ps = read_workbook(plm_file)
                es = read_workbook(erp_file)

                data_results = build_results(ps, es)

                st.session_state.plm_sheets = ps
                st.session_state.erp_sheets = es

                st.session_state.plm_filename = plm_file.name
                st.session_state.erp_filename = erp_file.name

                st.session_state.fingerprint = hashlib.sha256(
                    pb + eb
                ).hexdigest()

                st.success(
                    "PLM and ERPNext workbooks processed successfully."
                )

                st.subheader("Detected Workbook Sheets")

                c1, c2 = st.columns(2)

                with c1:
                    st.write("**PLM Sheets**")
                    st.write(list(ps.keys()))

                with c2:
                    st.write("**ERPNext Sheets**")
                    st.write(list(es.keys()))

                st.subheader("Analysis Recognition Report")

                for name, df in data_results.items():

                    if df.empty:
                        st.warning(
                            f"{name}: no matching data detected."
                        )
                    else:
                        st.success(
                            f"{name}: {len(df):,} records analysed."
                        )

                st.info(
                    "Open Executive Dashboard to view the analysis."
                )

            except Exception as exc:
                st.error(
                    f"Workbook processing error: {exc}"
                )

    elif plm_file is not None or erp_file is not None:
        st.warning(
            "Please upload both PLM and ERPNext workbooks."
        )

# ============================================================
# LOAD CURRENT DATA
# ============================================================

data = None

results = {
    key: pd.DataFrame()
    for key in [
        "BOM",
        "Inventory",
        "MRP",
        "Purchase",
        "ECO",
        "Supplier",
        "Production"
    ]
}

if (
    st.session_state.plm_sheets is not None
    and st.session_state.erp_sheets is not None
):
    data = {
        "PLM": st.session_state.plm_sheets,
        "ERP": st.session_state.erp_sheets
    }

    results = build_results(
        st.session_state.plm_sheets,
        st.session_state.erp_sheets
    )

bom = results["BOM"]
inventory = results["Inventory"]
mrp = results["MRP"]
purchase = results["Purchase"]
eco = results["ECO"]
supplier = results["Supplier"]
production = results["Production"]

# ============================================================
# EXECUTIVE DASHBOARD
# ============================================================

if page == "Executive Dashboard":

    st.header("Executive Dashboard")

    if data is None:

        st.warning(
            "Upload and process the PLM and ERPNext workbooks first."
        )

        st.info(
            "Go to Upload PLM & ERP Data in the navigation menu. "
            "Only two workbook uploads are required."
        )

    else:

        st.caption(
            f"PLM: {st.session_state.plm_filename} | "
            f"ERP: {st.session_state.erp_filename}"
        )

        st.subheader("Key Performance Indicators")

        metric([
            (
                "BOM Mismatches",
                int(
                    (bom["BOM_Status"] == "Mismatch").sum()
                ) if not bom.empty else "No data"
            ),
            (
                "Inventory Stockout Risk",
                int(
                    (inventory["Inventory_Risk"] == "Stockout Risk").sum()
                ) if not inventory.empty else "No data"
            ),
            (
                "MRP Shortages",
                int(
                    mrp["MRP_Status"].isin(
                        ["Shortage", "Critical Shortage"]
                    ).sum()
                ) if not mrp.empty else "No data"
            ),
            (
                "PO Delivery Risks",
                int(
                    purchase["Delivery_Risk"].isin(
                        ["Delayed", "Critical Delay", "Overdue"]
                    ).sum()
                ) if not purchase.empty else "No data"
            )
        ])

        metric([
            (
                "ECO Records",
                len(eco) if not eco.empty else "No data"
            ),
            (
                "Supplier Records",
                len(supplier) if not supplier.empty else "No data"
            ),
            (
                "Production Records",
                len(production) if not production.empty else "No data"
            )
        ])

        st.divider()

        st.subheader("Seven Intelligence Visualisations")

        c1, c2 = st.columns(2)

        with c1:
            show_chart(
                bom,
                "BOM_Status",
                "1. EBOM–MBOM Matching"
            )

        with c2:
            show_chart(
                inventory,
                "Inventory_Risk",
                "2. Inventory Stock Position"
            )

        c3, c4 = st.columns(2)

        with c3:
            show_chart(
                mrp,
                "MRP_Status",
                "3. MRP Material Shortages"
            )

        with c4:
            show_chart(
                purchase,
                "Delivery_Risk",
                "4. Purchase Order Delivery Risk"
            )

        c5, c6 = st.columns(2)

        with c5:
            show_chart(
                eco,
                "ECO_Impact",
                "5. Engineering Change Impact"
            )

        with c6:
            show_chart(
                supplier,
                "Supplier_Risk",
                "6. Supplier Performance"
            )

        show_chart(
            production,
            "Production_Risk",
            "7. Production Schedule Risk"
        )

        st.divider()

        st.subheader("Detailed Analysis Tables")

        with st.expander("BOM Comparison"):
            show_table(bom, "EBOM–MBOM Comparison")

        with st.expander("Inventory Details"):
            show_table(inventory, "Inventory Risk")

        with st.expander("MRP Details"):
            show_table(mrp, "Material Requirements Planning")

        with st.expander("Purchase Order Details"):
            show_table(purchase, "Purchase Order Risk")

        with st.expander("ECO Impact Details"):
            show_table(eco, "Engineering Change Impact")

        with st.expander("Supplier Details"):
            show_table(supplier, "Supplier Performance")

        with st.expander("Production Details"):
            show_table(production, "Production Schedule Risk")

# ============================================================
# INDIVIDUAL ANALYSIS PAGES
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

        st.warning(
            "Upload and process both workbooks first."
        )

    elif page == "BOM Comparison":

        show_table(bom, "EBOM–MBOM Comparison")
        show_chart(bom, "BOM_Status", "BOM Status")

    elif page == "Inventory Risk":

        show_table(inventory, "Inventory Risk Details")
        show_chart(
            inventory,
            "Inventory_Risk",
            "Inventory Stock Position"
        )

        if not inventory.empty:
            st.caption(
                "If no reorder level or safety stock is supplied, "
                "the dashboard identifies non-positive projected stock "
                "as stockout risk. It does not invent a reorder threshold."
            )

    elif page == "MRP Analysis":

        show_table(mrp, "MRP Material Requirements")

        if not mrp.empty:

            metric([
                (
                    "Total Shortage Quantity",
                    round(mrp["Shortage_Qty"].sum(), 2)
                ),
                (
                    "Shortage Records",
                    int(
                        mrp["MRP_Status"].isin(
                            ["Shortage", "Critical Shortage"]
                        ).sum()
                    )
                ),
                (
                    "Covered Records",
                    int(
                        (mrp["MRP_Status"] == "Covered").sum()
                    )
                )
            ])

            show_chart(
                mrp,
                "MRP_Status",
                "MRP Status"
            )

    elif page == "Purchase Order Risk":

        show_table(purchase, "Purchase Orders")

        show_chart(
            purchase,
            "Delivery_Risk",
            "Purchase Order Delivery Risk"
        )

    elif page == "ECO Impact":

        show_table(eco, "Engineering Change Impact")

        show_chart(
            eco,
            "ECO_Impact",
            "ECO Impact"
        )

    elif page == "Supplier Performance":

        show_table(supplier, "Supplier Performance")

        show_chart(
            supplier,
            "Supplier_Risk",
            "Supplier Risk"
        )

    elif page == "Production Risk":

        show_table(production, "Production Schedule Risk")

        show_chart(
            production,
            "Production_Risk",
            "Production Risk"
        )

# ============================================================
# DATA EXPLORER
# ============================================================

elif page == "Data Explorer":

    st.header("Data Explorer")

    if data is None:

        st.warning("Upload both workbooks first.")

    else:

        source_type = st.selectbox(
            "Select system",
            ["PLM", "ERP"]
        )

        sheets = data[source_type]

        if sheets:

            sheet_name = st.selectbox(
                "Select workbook sheet",
                list(sheets.keys())
            )

            df = sheets[sheet_name]

            show_table(df, sheet_name)

            if not df.empty:

                st.download_button(
                    "Download Selected Sheet as CSV",
                    data=df.to_csv(
                        index=False
                    ).encode("utf-8"),
                    file_name=f"{sheet_name}.csv",
                    mime="text/csv"
                )

# ============================================================
# FOOTER
# ============================================================

st.markdown("""
<div class="footer">
    PLM–ERP Intelligence Dashboard |
    Developed by TEJESHWNI KALEKAR
</div>
""", unsafe_allow_html=True)
