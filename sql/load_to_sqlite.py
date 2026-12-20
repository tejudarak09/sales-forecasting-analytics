"""
Load data/online_retail_ii_raw.csv into SQLite and run sql/queries.sql.

Run from the project root:  python sql/load_to_sqlite.py

Creates outputs/sales_forecasting.db (git-ignored, regenerable) and
outputs/sql_check_results.csv with the Q1/Q3 cross-check numbers, then
prints every query result so you can compare with outputs/kpi_summary.json.
"""

import csv
import sqlite3
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
CSV_FILE = BASE / "data" / "online_retail_ii_raw.csv"
SQL_FILE = BASE / "sql" / "queries.sql"
DB_FILE = BASE / "outputs" / "sales_forecasting.db"
CHECK_FILE = BASE / "outputs" / "sql_check_results.csv"

COLUMN_MAP = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def main():
    BASE.joinpath("outputs").mkdir(exist_ok=True)
    if DB_FILE.exists():
        DB_FILE.unlink()

    print(f"Reading {CSV_FILE.name} ...")
    df = pd.read_csv(CSV_FILE, dtype={"Invoice": str, "StockCode": str})
    df = df.rename(columns=COLUMN_MAP)
    print(f"Rows in CSV: {len(df):,}")

    conn = sqlite3.connect(DB_FILE)
    df.to_sql("invoice_lines", conn, index=False, chunksize=50_000)
    conn.execute("CREATE INDEX idx_invoice_date ON invoice_lines(invoice_date)")
    conn.commit()
    print(f"Loaded into {DB_FILE} (table: invoice_lines)")

    # Split queries.sql into statements and run each one.
    sql_text = SQL_FILE.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql_text.split(";\n") if s.strip()]
    check_rows = []
    for i, stmt in enumerate(statements, start=1):
        cur = conn.execute(stmt)
        cols = [d[0] for d in cur.description]
        rows = cur.fetchall()
        print(f"\n--- Query {i}: {len(rows)} row(s) ---")
        print(" | ".join(cols))
        for row in rows[:30]:
            print(" | ".join(str(v) for v in row))
        if len(rows) > 30:
            print(f"... ({len(rows) - 30} more rows)")
        if i in (1, 3):  # Q1 raw/clean counts, Q3 total revenue cross-check
            for col, val in zip(cols, rows[0]):
                check_rows.append({"check": f"Q{i}.{col}", "value": val})

    with open(CHECK_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["check", "value"])
        writer.writeheader()
        writer.writerows(check_rows)
    print(f"\nWrote {CHECK_FILE}")
    print("Compare Q1/Q3 above with raw_rows / clean_rows / "
          "revenue_complete_months_gbp in outputs/kpi_summary.json.")
    conn.close()


if __name__ == "__main__":
    main()
