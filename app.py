import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import re
from datetime import date

st.set_page_config(
    page_title="PLM–ERP Intelligence Dashboard",
    page_icon="📊",
    layout="wide"
)

# -------------------- COLOUR SYSTEM --------------------
RED = "#B71C1C"       # strong red, not pink
AMBER = "#F9A825"     # amber
GREEN = "#1B5E20"     # dark green
BLUE = "#1565C0"
PURPLE = "#6A1B9A"
TEAL = "#00796B"
GREY = "#546E7A"
DARK = "#172B4D"

st.markdown("""
<style>
.stApp { background: #F3F6FB; }
h1,h2,h3 { color: #172B4D; }
[data-testid="stMetric"] {
  background: #FFFFFF; border: 1px solid #D7DFEA;
  padding: 14px; border-radius: 12px;
}
div[data-testid="stFileUploader"] {
  background: #FFFFFF; border: 1px dashed #90A4AE;
  border-radius: 10px; padding: 10px;
}
.risk-high {background:#B71C1C;color:#FFFFFF;padding:7px 11px;border-radius:6px;font-weight:700}
.risk-medium {background:#F9A825;color:#202020;padding:7px 11px;border-radius:6px;font-weight:700}
.risk-low {background:#1B5E20;color:#FFFFFF;padding:7px 11px;border-radius:6px;font-weight:700}
.risk-unknown {background:#546E7A;color:#FFFFFF;padding:7px 11px;border-radius:6px;font-weight:700}
</style>
""", unsafe_allow_html=True)

# -------------------- HELPERS --------------------
def norm(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())

def find_col(df, candidates):
    if df is None or df.empty:
        return None
    cols = {norm(c): c for c in df.columns}
    for candidate in candidates:
        key = norm(candidate)
        if key in cols:
            return cols[key]
    for candidate in candidates:
        key = norm(candidate)
        if len(key) >= 4:
            for n, original in cols.items():
                if key in n or n in key:
                    return original
    return None

def to_num(series):
    return pd.to_numeric(series, errors="coerce")

def to_date(series):
    return pd.to_datetime(series, errors="coerce", dayfirst=True)

def load_workbook(upload):
    """One uploaded CSV or Excel workbook; Excel sheets are all read."""
    if upload is None:
        return {}
    try:
        if upload.name.lower().endswith(".csv"):
            return {upload.name: pd.read_csv(upload)}
        book = pd.read_excel(upload, sheet_name=None)
        return {str(k): v for k, v in book.items() if isinstance(v, pd.DataFrame)}
    except Exception as exc:
        st.error(f"Could not read {upload.name}: {exc}")
        return {}

def combine_sheets(sheets):
    """Combine compatible sheets, retaining source-sheet label."""
    frames = []
    for sheet_name, frame in sheets.items():
        if frame is None or frame.empty:
            continue
        temp = frame.copy()
        temp["_source_sheet"] = sheet_name
        frames.append(temp)
    if not frames:
        return pd.DataFrame()
    # Concatenation preserves all fields; columns absent in a sheet remain blank.
    return pd.concat(frames, ignore_index=True, sort=False)

def get_ids(df):
