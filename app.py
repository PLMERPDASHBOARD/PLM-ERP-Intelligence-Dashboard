
import sqlite3
import os
import json
import hashlib
from datetime import datetime

DB_PATH = os.environ.get("DB_PATH", "plm_erp_reports.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            report_id TEXT PRIMARY KEY,
            created_at TEXT,
            plm_filename TEXT,
            erp_filename TEXT,
            fingerprint TEXT UNIQUE,
            metrics_json TEXT,
            tables_json TEXT,
            plm_file BLOB,
            erp_file BLOB
        )
    """)

    # Check existing database columns
    existing_columns = {
        row[1]
        for row in conn.execute(
            "PRAGMA table_info(reports)"
        ).fetchall()
    }

    # Add columns missing from older database versions
    required_columns = {
        "created_at": "TEXT",
        "plm_filename": "TEXT",
        "erp_filename": "TEXT",
        "fingerprint": "TEXT",
        "metrics_json": "TEXT",
        "tables_json": "TEXT",
        "plm_file": "BLOB",
        "erp_file": "BLOB"
    }

    for column, column_type in required_columns.items():
        if column not in existing_columns:
            conn.execute(
                f"ALTER TABLE reports ADD COLUMN {column} {column_type}"
            )

    # Preserve old metrics data if the old column exists
    if "metrics" in existing_columns:
        conn.execute("""
            UPDATE reports
            SET metrics_json = metrics
            WHERE metrics_json IS NULL
        """)

    conn.commit()
    return conn
