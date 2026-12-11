# ============================================================
# PLM-ERP INTELLIGENCE DASHBOARD
# Developed by TEJESHWNI KALEKAR
# Updated dashboard deployment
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
.stApp {background:linear-gradient(180deg,#F4F7FB 0%,#EEF3F8 100%);}
.block-container {padding-top:1.3rem;padding-bottom:2rem;max-width:1500px;}
.dashboard-header {background:linear-gradient(110deg,#142B4A 0%,#174E73 55%,#087E8B 100%);padding:28px 32px;border-radius:18px;color:white;margin-bottom:22px;box-shadow:0 8px 24px rgba(20,43,74,.16);}
.dashboard-header h1 {color:white;font-size:2rem;letter-spacing:.4px;margin-bottom:6px;}
.dashboard-header p {color:#E8F3FA;margin:3px 0;}
div[data-testid="stMetric"] {background:white;border:1px solid #DCE5EF;border-left:5px solid #1565C0;padding:15px 16px;border-radius:13px;box-shadow:0 3px 12px rgba(27,55,85,.06);}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:14px;}
section[data-testid="stSidebar"] {background:#EAF0F6;}
.footer {text-align:center;color:#607D8B;padding:24px 10px;font-size:12px;}
.status-pill {display:inline-block;padding:5px 10px;border-radius:20px;font-weight:700;font-size:12px;margin:2px;}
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

