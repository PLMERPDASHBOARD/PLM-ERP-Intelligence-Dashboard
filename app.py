
import streamlit as st
import pandas as pd
import plotly.express as px
import re
from datetime import date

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

st.markdown("""
<style>
.stApp {background-color:#F5F7FA;}
.block-container {padding-top:1rem;}
h1,h2,h3 {color:#17324D;}
[data-testid="stMetric"] {
    background:white;
    border:1px solid #DCE3EA;
    padding:14px;
    border-radius:10px;
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# COLUMN ALIASES
# ============================================================

ALIASES = {
    "component_id": [
        "component_id", "component id", "part_id", "part id",
        "item_code", "item code", "component_code",
        "part_number", "material_code"
    ],
    "product_id": [
        "product_id", "product id", "assembly_id",
        "parent_item", "item_id"
    ],
    "component_name": [
        "component_name", "component name", "part_name",
        "item_name", "description"
    ],
    "quantity": [
        "quantity", "qty", "bom_qty", "component_quantity",
        "usage_quantity"
    ],
    "old_quantity": [
        "old_quantity", "previous_quantity", "qty_old",
        "qty_before"
    ],
    "new_quantity": [
        "new_quantity", "updated_quantity", "qty_new",
        "qty_after"
    ],
    "available_stock": [
        "available_stock", "on_hand", "stock",
        "quantity_on_hand"
    ],
    "reserved_stock": [
        "reserved_stock", "allocated_stock",
        "reserved_qty", "reserved"
    ],
    "required_quantity": [
        "required_quantity", "demand_qty",
        "planned_quantity", "requirement_qty"
    ],
    "open_po_quantity": [
        "open_po_quantity", "open_po_qty",
        "pending_po_qty", "po_open_qty"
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
    "production_quantity": [
        "production_quantity", "order_quantity",
        "batch_quantity", "planned_qty"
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


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def find_col(df, key):
    if df is None or df.empty:
        return None

    aliases = {normalize(x) for x in ALIASES.get(key, [key])}

    for col in df.columns:
        if normalize(col) in aliases:
            return col

    return None


def number(series):
    return pd.to_numeric(series, errors="coerce")


def dates(series):
    return pd.to_datetime(series, errors="coerce", dayfirst=False)


def canonical(df, keys):
    result = df.copy()

    for key in keys:
        col = find_col(result, key)

        if col is not None:
            result["__" + key] = result[col]

    return result


def read_workbook(file):
    if file is None:
        return {}

    try:
        if file.name.lower().endswith(".csv"):
            return {"CSV": pd.read_csv(file)}

        return pd.read_excel(file, sheet_name=None)

    except Exception as error:
        st.error(f"File reading error: {error}")
        return {}


def combine(sheets):
    frames = []

    for name, df in sheets.items():
        if df is not None and not df.empty:
            temp = df.copy()
            temp["_source_sheet"] = name
            frames.append(temp)

    if not frames:
        return pd.DataFrame()

    return pd.concat(frames, ignore_index=True, sort=False)


def choose_sheet(sheets, keywords):
    for name, df in sheets.items():
        normalized_name = normalize(name)

        if any(normalize(word) in normalized_name for word in keywords):
            if not df.empty:
                return df.copy()

    return pd.DataFrame()


def metric(items):
    columns = st.columns(len(items))

    for column, (label, value) in zip(columns, items):
        column.metric(label, value)


def table(df):
    if df is None or df.empty:
        st.info("Data unavailable: required columns or records were not found.")
    else:
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )


# ============================================================
# HEADER AND FILE UPLOAD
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
        type=["csv", "xlsx", "xls"],
        key="plm"
    )

    erp_file = st.file_uploader(
        "Upload ERP workbook",
        type=["csv", "xlsx", "xls"],
        key="erp"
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
            "Data Validation",
            "Data Explorer"
        ]
    )

    st.caption("Manual workbook upload version. No live API connection is claimed.")

plm_sheets = read_workbook(plm_file)
erp_sheets = read_workbook(erp_file)

if plm_file is None or erp_file is None:
    st.info("Upload one PLM workbook and one ERP workbook to begin.")

    st.markdown("""
    **Suggested PLM workbook sheets**

    - EBOM
    - Product Master
    - ECO
    - BOM Revision History

    **Suggested ERP workbook sheets**

    - MBOM
    - Inventory
    - MRP
    - Purchase Orders
    - Supplier Performance
    - Production Orders

    Excel sheets are read automatically from each uploaded workbook.
    """)

    st.stop()

plm_all = combine(plm_sheets)
erp_all = combine(erp_sheets)

if plm_all.empty or erp_all.empty:
    st.error("One or both workbooks contain no readable records.")
    st.stop()

# ============================================================
# IDENTIFY SOURCE SHEETS
# ============================================================

plm_bom = choose_sheet(plm_sheets, ["ebom", "bom", "productstructure"])
plm_eco = choose_sheet(plm_sheets, ["eco", "ecn", "engineeringchange"])

erp_mbom = choose_sheet(erp_sheets, ["mbom", "manufacturingbom"])
erp_inventory = choose_sheet(erp_sheets, ["inventory", "stock"])
erp_mrp = choose_sheet(erp_sheets, ["mrp", "materialrequirement"])
erp_po = choose_sheet(erp_sheets, ["purchaseorder", "procurement"])
erp_supplier = choose_sheet(erp_sheets, ["supplier", "vendor"])
erp_production = choose_sheet(erp_sheets, ["productionorder", "workorder"])

# A missing dedicated sheet is not silently treated as a valid table.
# Combined workbook fallback is used only to discover relevant columns.
if plm_bom.empty:
    plm_bom = plm_all
if plm_eco.empty:
    plm_eco = plm_all
if erp_mbom.empty:
    erp_mbom = erp_all
if erp_inventory.empty:
    erp_inventory = erp_all
if erp_mrp.empty:
    erp_mrp = erp_all
if erp_po.empty:
    erp_po = erp_all
if erp_supplier.empty:
    erp_supplier = erp_all
if erp_production.empty:
    erp_production = erp_all

today = pd.Timestamp(date.today())

# ============================================================
# 1. EBOM–MBOM MATCHING
# ============================================================

p = canonical(plm_bom, ["component_id", "product_id", "quantity"])
e = canonical(erp_mbom, ["component_id", "product_id", "quantity"])

bom = pd.DataFrame()

if "__component_id" in p and "__component_id" in e:

    p["__component_id"] = p["__component_id"].astype(str).str.strip()
    e["__component_id"] = e["__component_id"].astype(str).str.strip()

    p_columns = ["__component_id"]
    e_columns = ["__component_id"]

    if "__product_id" in p and "__product_id" in e:
        p_columns.append("__product_id")
        e_columns.append("__product_id")

    if "__quantity" in p:
        p_columns.append("__quantity")

    if "__quantity" in e:
        e_columns.append("__quantity")

    p = p[p_columns].drop_duplicates()
    e = e[e_columns].drop_duplicates()

    if "__quantity" in p:
        p = p.rename(columns={"__quantity": "PLM_Quantity"})

    if "__quantity" in e:
        e = e.rename(columns={"__quantity": "ERP_Quantity"})

    join = ["__component_id"]

    if "__product_id" in p and "__product_id" in e:
        join.append("__product_id")

    bom = p.merge(e, on=join, how="outer", indicator=True)

    bom["Match_Status"] = bom["_merge"].map({
        "both": "Matched",
        "left_only": "PLM only",
        "right_only": "ERP only"
    })

    if "PLM_Quantity" in bom and "ERP_Quantity" in bom:
        bom["Quantity_Difference"] = (
            number(bom["ERP_Quantity"]) -
            number(bom["PLM_Quantity"])
        )

    bom = bom.drop(columns="_merge")
    bom = bom.rename(columns={
        "__component_id": "Component_ID",
        "__product_id": "Product_ID"
    })

# ============================================================
# 2. INVENTORY
# ============================================================

inv = canonical(
    erp_inventory,
    ["component_id", "available_stock", "reserved_stock"]
)

inventory = pd.DataFrame()

if "__component_id" in inv and "__available_stock" in inv:

    inventory["Component_ID"] = inv["__component_id"]
    inventory["Available_Stock"] = number(inv["__available_stock"])

    if "__reserved_stock" in inv:
        inventory["Reserved_Stock"] = number(inv["__reserved_stock"]).fillna(0)
    else:
        inventory["Reserved_Stock"] = 0

    inventory["Net_Available"] = (
        inventory["Available_Stock"] -
        inventory["Reserved_Stock"]
    )

    inventory = inventory.drop_duplicates("Component_ID")

# ============================================================
# 3. MRP
# ============================================================

m = canonical(
    erp_mrp,
    [
        "component_id",
        "required_quantity",
        "available_stock",
        "reserved_stock",
        "open_po_quantity",
        "required_date"
    ]
)

mrp = pd.DataFrame()

if "__component_id" in m and "__required_quantity" in m:

    mrp["Component_ID"] = m["__component_id"]
    mrp["Required_Quantity"] = number(m["__required_quantity"])

    mrp["Available_Stock"] = (
        number(m["__available_stock"])
        if "__available_stock" in m else 0
    )

    mrp["Reserved_Stock"] = (
        number(m["__reserved_stock"]).fillna(0)
        if "__reserved_stock" in m else 0
    )

    mrp["Open_PO_Quantity"] = (
        number(m["__open_po_quantity"]).fillna(0)
        if "__open_po_quantity" in m else 0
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
    ).fillna(0).round(1)

    mrp["Risk"] = mrp["Shortage"].apply(
        lambda x: "High" if x > 0 else "Low"
    )

    if "__required_date" in m:
        mrp["Required_Date"] = (
            pd.to_datetime(m["__required_date"], errors="coerce")
            .dt.strftime("%Y-%m-%d")
        )

# ============================================================
# 4. PURCHASE ORDER DELIVERY RISKS
# ============================================================

po_data = canonical(
    erp_po,
    [
        "po_number", "component_id", "supplier_id",
        "expected_delivery_date", "actual_delivery_date",
        "required_date", "open_po_quantity"
    ]
)

po = pd.DataFrame()

if "__expected_delivery_date" in po_data:

    for key in [
        "po_number", "component_id", "supplier_id",
        "open_po_quantity"
    ]:
        if "__" + key in po_data:
            po[key] = po_data["__" + key]

    po["Expected_Delivery_Date"] = pd.to_datetime(
        po_data["__expected_delivery_date"],
        errors="coerce"
    )

    if "__actual_delivery_date" in po_data:
        po["Actual_Delivery_Date"] = pd.to_datetime(
            po_data["__actual_delivery_date"],
            errors="coerce"
        )

    if "__required_date" in po_data:
        po["Required_Date"] = pd.to_datetime(
            po_data["__required_date"],
            errors="coerce"
        )

    po["Days_To_Expected"] = (
        po["Expected_Delivery_Date"] - today
    ).dt.days

    def po_risk(days):
        if pd.isna(days):
            return "Unknown"
        if days < 0:
            return "High"
        if days <= 3:
            return "Medium"
        return "Low"

    po["Delivery_Risk"] = po["Days_To_Expected"].apply(po_risk)

    if "Required_Date" in po:
        po["Late_Against_Required_Date"] = (
            po["Expected_Delivery_Date"] > po["Required_Date"]
        )

    for column in [
        "Expected_Delivery_Date",
        "Actual_Delivery_Date",
        "Required_Date"
    ]:
        if column in po:
            po[column] = po[column].dt.strftime("%Y-%m-%d")

    po = po.rename(columns={
        "po_number": "PO_Number",
        "component_id": "Component_ID",
        "supplier_id": "Supplier_ID",
        "open_po_quantity": "Open_PO_Quantity"
    })

# ============================================================
# 5. ENGINEERING CHANGE IMPACT
# ============================================================

c = canonical(
    plm_eco,
    [
        "component_id", "eco_id", "eco_status",
        "old_quantity", "new_quantity",
        "effective_date", "production_quantity"
    ]
)

eco = pd.DataFrame()

if (
    "__component_id" in c and
    "__old_quantity" in c and
    "__new_quantity" in c
):

    eco["Component_ID"] = c["__component_id"]
    eco["Old_Quantity"] = number(c["__old_quantity"])
    eco["New_Quantity"] = number(c["__new_quantity"])

    eco["Quantity_Change"] = (
        eco["New_Quantity"] - eco["Old_Quantity"]
    )

    if "__production_quantity" in c:
        eco["Production_Quantity"] = number(
            c["__production_quantity"]
        )
    else:
        eco["Production_Quantity"] = 1

    eco["Additional_Material_Requirement"] = (
        eco["Quantity_Change"].clip(lower=0) *
        eco["Production_Quantity"]
    )

    if "__eco_id" in c:
        eco["ECO_ID"] = c["__eco_id"]

    if "__eco_status" in c:
        eco["ECO_Status"] = c["__eco_status"]

    if "__effective_date" in c:
        eco["Effective_Date"] = pd.to_datetime(
            c["__effective_date"], errors="coerce"
        ).dt.strftime("%Y-%m-%d")

# ============================================================
# 6. SUPPLIER PERFORMANCE
# ============================================================

s = canonical(
    erp_supplier,
    [
        "supplier_id", "supplier_name",
        "expected_delivery_date", "actual_delivery_date"
    ]
)

supplier = pd.DataFrame()

if (
    "__supplier_id" in s and
    "__expected_delivery_date" in s and
    "__actual_delivery_date" in s
):

    supplier["Supplier_ID"] = s["__supplier_id"]

    if "__supplier_name" in s:
        supplier["Supplier_Name"] = s["__supplier_name"]

    expected = pd.to_datetime(
        s["__expected_delivery_date"], errors="coerce"
    )

    actual = pd.to_datetime(
        s["__actual_delivery_date"], errors="coerce"
    )

    supplier["Delay_Days"] = (actual - expected).dt.days

    supplier["Delivery_Status"] = supplier["Delay_Days"].apply(
        lambda x: "Unknown" if pd.isna(x)
        else ("Late" if x > 0 else "On time / Early")
    )

    supplier["On_Time_Flag"] = supplier["Delay_Days"].apply(
        lambda x: pd.NA if pd.isna(x) else int(x <= 0)
    )

# ============================================================
# 7. PRODUCTION SCHEDULE
# ============================================================

pr = canonical(
    erp_production,
    [
        "production_order_id", "product_id",
        "production_quantity", "production_start_date",
        "production_end_date", "status"
    ]
)

production = pd.DataFrame()

if "__production_order_id" in pr:

    production["Production_Order_ID"] = pr["__production_order_id"]

    for key, label in [
        ("product_id", "Product_ID"),
        ("production_quantity", "Production_Quantity"),
        ("status", "Status")
    ]:
        if "__" + key in pr:
            production[label] = pr["__" + key]

    if "__production_start_date" in pr:
        production["Start_Date"] = pd.to_datetime(
            pr["__production_start_date"], errors="coerce"
        )

    if "__production_end_date" in pr:
        production["End_Date"] = pd.to_datetime(
            pr["__production_end_date"], errors="coerce"
        )

        def schedule_risk(value):
            if pd.isna(value):
                return "Unknown"
            days = (value.normalize() - today.normalize()).days
            if days < 0:
                return "High"
            if days <= 3:
                return "Medium"
            return "Low"

        production["Schedule_Risk"] = production["End_Date"].apply(
            schedule_risk
        )

    for column in ["Start_Date", "End_Date"]:
        if column in production:
            production[column] = production[column].dt.strftime("%Y-%m-%d")

# ============================================================
# DATA VALIDATION
# ============================================================

def validation(source, df, required):
    rows = []

    for key in required:
        col = find_col(df, key)

        rows.append({
            "Source": source,
            "Required_Field": key,
            "Detected_Column": col if col else "Not found",
            "Validation": "Present" if col else "Missing"
        })

    return rows


quality = []

quality += validation(
    "PLM BOM", plm_bom,
    ["component_id", "quantity"]
)

quality += validation(
    "PLM ECO", plm_eco,
    ["component_id", "old_quantity", "new_quantity"]
)

quality += validation(
    "ERP Inventory", erp_inventory,
    ["component_id", "available_stock"]
)

quality += validation(
    "ERP MRP", erp_mrp,
    ["component_id", "required_quantity"]
)

quality += validation(
    "ERP Purchase Orders", erp_po,
    ["po_number", "expected_delivery_date"]
)

quality += validation(
    "ERP Supplier", erp_supplier,
    ["supplier_id", "expected_delivery_date", "actual_delivery_date"]
)

quality += validation(
    "ERP Production", erp_production,
    ["production_order_id", "production_end_date"]
)

quality_df = pd.DataFrame(quality)

# ============================================================
# EXECUTIVE DASHBOARD — ALL SEVEN VISUALS
# ============================================================

if page == "Executive Dashboard":

    st.header("Executive Dashboard")

    metric([
        ("PLM Records", f"{len(plm_all):,}"),
        ("ERP Records", f"{len(erp_all):,}"),
        ("BOM Components", f"{len(bom):,}"),
        (
            "MRP Shortage Lines",
            f"{int((mrp['Shortage'] > 0).sum()):,}"
            if not mrp.empty else "Unknown"
        )
    ])

    st.divider()

    # 1. BOM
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
        st.warning("BOM matching data unavailable.")

    # 2. Inventory
    st.subheader("2. Inventory Availability")

    if not inventory.empty:
        metric([
            ("Inventory Components", len(inventory)),
            ("Net Available Stock", f"{inventory['Net_Available'].sum():,.0f}")
        ])

        st.plotly_chart(
            px.bar(
                inventory.nlargest(10, "Net_Available"),
                x="Component_ID",
                y="Net_Available",
                color="Net_Available",
                color_continuous_scale="Blues",
                title="Top components by net available stock"
            ),
            use_container_width=True
        )
    else:
        st.warning("Inventory data unavailable.")

    # 3. MRP
    st.subheader("3. MRP Shortage and Supply Coverage")

    if not mrp.empty:
        metric([
            ("Shortage Lines", int((mrp["Shortage"] > 0).sum())),
            ("Total Shortage", f"{mrp['Shortage'].sum():,.0f}"),
            ("Average Coverage", f"{mrp['Coverage_Percent'].mean():.1f}%")
        ])

        st.plotly_chart(
            px.bar(
                mrp.nlargest(10, "Shortage"),
                x="Component_ID",
                y="Shortage",
                color="Shortage",
                color_continuous_scale=["#F9A825", RED],
                title="Highest material shortages"
            ),
            use_container_width=True
        )
    else:
        st.warning("MRP data unavailable.")

    # 4. PO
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

        if "Late_Against_Required_Date" in po:
            st.metric(
                "Expected after required date",
                int(po["Late_Against_Required_Date"].fillna(False).sum())
            )
    else:
        st.warning("Purchase-order delivery dates unavailable.")

    # 5. ECO
    st.subheader("5. Engineering Change Material Impact")

    if not eco.empty:
        metric([
            ("ECO Component Lines", len(eco)),
            (
                "Additional Material",
                f"{eco['Additional_Material_Requirement'].sum():,.0f}"
            )
        ])

        st.plotly_chart(
            px.bar(
                eco,
                x="Component_ID",
                y="Additional_Material_Requirement",
                color="Additional_Material_Requirement",
                color_continuous_scale=["#F9A825", RED],
                title="Additional material requirement by component"
            ),
            use_container_width=True
        )
    else:
        st.warning("ECO quantity-change data unavailable.")

    # 6. Supplier
    st.subheader("6. Supplier Delivery Performance")

    if not supplier.empty:
        summary = supplier.groupby("Supplier_ID", dropna=False).agg(
            Deliveries=("Delay_Days", "count"),
            Average_Delay=("Delay_Days", "mean"),
            On_Time_Rate=("On_Time_Flag", "mean")
        ).reset_index()

        summary["On_Time_Rate"] = (
            summary["On_Time_Rate"] * 100
        ).round(1)

        st.plotly_chart(
            px.bar(
                summary,
                x="Supplier_ID",
                y="Average_Delay",
                color="Average_Delay",
                color_continuous_scale=["#2E7D32", AMBER, RED],
                title="Average supplier delivery delay"
            ),
            use_container_width=True
        )
    else:
        st.warning("Supplier delivery performance unavailable.")

    # 7. Production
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
    else:
        st.warning("Production schedule data unavailable.")

    st.info(
        "Only detected data is used for calculations. Missing information "
        "is reported as unavailable and must not be interpreted as low risk. "
        "This dashboard currently analyses manually uploaded files."
    )

# ============================================================
# DETAIL PAGES
# ============================================================

elif page == "BOM Matching":
    st.header("EBOM–MBOM Matching")
    table(bom)

elif page == "Inventory and MRP":
    st.header("Inventory")
    table(inventory)
    st.header("MRP")
    table(mrp)

elif page == "Purchase Order Risks":
    st.header("Purchase Order Delivery Risks")
    table(po)

elif page == "Engineering Change Impact":
    st.header("Engineering Change Impact")
    st.write(
        "Additional material = max(New BOM quantity − Old BOM quantity, 0) "
        "× Production quantity."
    )
    table(eco)

elif page == "Supplier Performance":
    st.header("Supplier Performance")
    table(supplier)

    if not supplier.empty:
        st.subheader("Supplier Summary")

        summary = supplier.groupby("Supplier_ID", dropna=False).agg(
            Deliveries=("Delay_Days", "count"),
            Average_Delay=("Delay_Days", "mean"),
            On_Time_Rate=("On_Time_Flag", "mean")
        ).reset_index()

        summary["On_Time_Rate"] = (
            summary["On_Time_Rate"] * 100
        ).round(1)

        table(summary)

elif page == "Production Schedule":
    st.header("Production Schedule")
    table(production)

elif page == "Data Validation":
    st.header("Workbook Data Validation")

    metric([
        (
            "Fields Detected",
            int((quality_df["Validation"] == "Present").sum())
        ),
        (
            "Fields Missing",
            int((quality_df["Validation"] == "Missing").sum())
        ),
        ("Validation Checks", len(quality_df))
    ])

    table(quality_df)

    st.caption(
        "Present means a matching column name was found. "
        "It does not guarantee that every row has valid data."
    )

elif page == "Data Explorer":
    st.header("Technical Data Explorer")

    source = st.selectbox("Select workbook", ["PLM", "ERP"])
    sheets = plm_sheets if source == "PLM" else erp_sheets

    if sheets:
        sheet_name = st.selectbox("Select sheet", list(sheets.keys()))
        selected = sheets[sheet_name]

        st.write(
            f"Rows: {len(selected):,} | Columns: {len(selected.columns):,}"
        )

        table(selected)

        st.download_button(
            "Download selected sheet as CSV",
            selected.to_csv(index=False).encode("utf-8"),
            file_name="selected_data.csv",
            mime="text/csv"
        )

# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "PLM–ERP Intelligence Dashboard | "
    "Manual workbook upload implementation | "
    "Developed by TEJESHWNI KALEKAR"
)

