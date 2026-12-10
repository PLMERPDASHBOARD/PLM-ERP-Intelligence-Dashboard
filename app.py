
def get_connection():
    connection = sqlite3.connect(
        DB_PATH,
        timeout=30,
        check_same_thread=False
    )

    connection.execute("PRAGMA busy_timeout = 30000")

    connection.execute("""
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

    # Check the existing database structure
    existing_columns = {
        row[1]
        for row in connection.execute(
            "PRAGMA table_info(reports)"
        ).fetchall()
    }

    # Add missing columns to older database tables
    required_columns = {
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

    for column, data_type in required_columns.items():
        if column not in existing_columns:
            connection.execute(
                f"ALTER TABLE reports ADD COLUMN {column} {data_type}"
            )

    connection.commit()
    return connection
