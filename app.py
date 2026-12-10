import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import date
import re

st.set_page_config(page_title="PLM–ERP Intelligence Dashboard", page_icon="📊", layout="wide")

# ----------------------------- THEME -----------------------------------------
RED = "#B71C1C"
AMBER = "#F9A825"
GREEN = "#1B5E20"
GREY = "#546E7A"
BLUE = "#1565C0"

st.markdown(f"""
<style>
.stApp {{ background-color: #F7F9FC; }}
.block-container {{ padding-top: 1.2rem; padding-bottom: 2rem; }}
h1, h2, h3 {{ color: #17324D; }}
[data-testid="stMetric"] {{ background: white; border: 1px solid #DCE3EA; padding: 14px; border-radius: 10px; }}
div[data-testid="stDataFrame"] {{ background: white; }}
</style>
""", unsafe_allow_html=True)

# ----------------------------- HELPERS ---------------------------------------
def norm(value):
    """Normalize a column name for flexible matching."""
    return re.sub(r"[^a-z0-9]", "", str(value).lower())

ALIASES = {
    "product_id": ["product_id", "product id", "parent_item", "parent item", "assembly_id", "assembly id", "item_id"],
    "component_id": ["component_id", "component id", "part_id", "part id", "item_code", "item code", "component_code", "component code", "part_number", "part number", "material_code", "material code"],
    "component_name": ["component_name", "component name", "part_name", "part name", "item_name", "item name", "description", "material_description"],
    "bom_type": ["bom_type", "bom type", "structure_type", "structure type"],
    "revision": ["revision", "rev", "revision_code", "revision code", "bom_revision"],
    "quantity": ["quantity", "qty", "component_quantity", "component qty", "bom_qty", "bom qty", "usage_quantity"],
    "old_quantity": ["old_quantity", "old quantity", "previous_quantity", "previous qty", "qty_old", "qty_before"],
    "new_quantity": ["new_quantity", "new quantity", "updated_quantity", "updated qty", "qty_new", "qty_after"],
    "eco_id": ["eco_id", "eco id", "ecn", "change_order", "change order", "engineering_change_id"],
    "eco_status": ["eco_status", "eco status", "change_status", "change status", "approval_status"],
    "effective_date": ["effective_date", "effective date", "implementation_date", "implementation date"],
    "available_stock": ["available_stock", "available stock", "on_hand", "on hand", "stock", "quantity_on_hand"],
    "reserved_stock": ["reserved_stock", "reserved stock", "allocated_stock", "allocated stock", "reserved_qty"],
    "required_quantity": ["required_quantity", "required quantity", "demand_qty", "demand qty", "planned_quantity", "planned qty", "requirement_qty", "requirement quantity"],
    "open_po_quantity": ["open_po_quantity", "open po quantity", "open_po_qty", "open po qty", "pending_po_qty", "po_open_qty"],
    "po_number": ["po_number", "po number", "purchase_order", "purchase order", "purchase_order_number"],
    "supplier_id": ["supplier_id", "supplier id", "vendor_id", "vendor id", "supplier_code"],
    "supplier_name": ["supplier_name", "supplier name", "vendor_name", "vendor name"],
    "order_date": ["order_date", "order date", "po_date", "po date"],
    "expected_delivery_date": ["expected_delivery_date", "expected delivery date", "promised_date", "promised date", "delivery_date", "delivery date", "due_date", "due date"],
    "actual_delivery_date": ["actual_delivery_date", "actual delivery date", "received_date", "received date", "actual_receipt_date"],
    "required_date": ["required_date", "required date", "material_required_date", "material required date", "need_by_date", "need by date"],
    "production_order_id": ["production_order_id", "production order id", "production_order", "production order", "work_order"],
    "production_start_date": ["production_start_date", "production start date", "start_date", "start date"],
    "production_end_date": ["production_end_date", "production end date", "finish_date", "finish date", "completion_date"],
    "production_quantity": ["production_quantity", "production quantity", "order_quantity", "order quantity", "batch_quantity", "batch qty"],
    "status": ["status", "order_status", "order status", "production_status"],
}


def find_col(df, key):
    """Return the first matching column name, or None."""
    if df is None or df.empty:
        return None
    wanted = {norm(x) for x in ALIASES.get(key, [key])}
    for col in df.columns:
        if norm(col) in wanted:
            return col
    # Allow common prefixes/suffixes, but avoid matching very short names.
    for col in df.columns:
        current = norm(col)
        if len(current) >= 7 and any(x in current for x in wanted if len(x) >= 7):
            return col
    return None


def get_ids(df):
    """Extract component identifiers safely from a dataframe."""
    col = find_col(df, "component_id")
    if col is None:
        return []
    return df[col].dropna().astype(str).str.strip().replace("", pd.NA).dropna().unique().tolist()


def to_num(series):
    return pd.to_numeric(series, errors="coerce").fillna(0)


def to_dates(series):
    return pd.to_datetime(series, errors="coerce", dayfirst=False)


def read_workbook(uploaded_file, source_label):
    """Read CSV or every sheet in an Excel workbook into named dataframes."""
