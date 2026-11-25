
from pathlib import Path
import sqlite3 
import csv
from decimal import Decimal
from contextlib import closing

def to_money_units(amount):
    scaled = amount * 10_000
    if scaled != scaled.to_integral_value():
        raise ValueError(f"Amount exceeds four decimal places: {amount}")
    return int(scaled)

def prepare_sale(row):
    return {
        "invoice_id": row["invoice_id"],
        "sale_date": row["sale_date"],
        "branch_code": row["branch"],
        "customer_type": row["customer_type"],
        "gender": row["gender"],
        "product_line": row["product_line"],
        "payment": row["payment"],
        "tax_units": to_money_units(Decimal(row["tax_5_percent_value"])),
        "total_units": to_money_units(Decimal(row["total_value"])),
        "rating": float(row["rating_value"]) if row["rating_value"] else None,
        "total_recovered": {"True": 1, "False": 0}[row["total_recovered"]],
        "source_file": row["source_file"],
        "source_row": int(row["source_row"]),
    }

accepted_path = Path("data/clean/accepted_sales.csv")
with accepted_path.open(encoding="utf-8", newline="") as source:
    invoices = list(csv.DictReader(source))

sale_rows = [prepare_sale(row) for row in invoices]
print("Prepared invoices:", len(sale_rows))

with closing(sqlite3.connect("data/clean/retail_sales.db")) as connection:
    connection.execute("PRAGMA foreign_keys = ON")
    enabled = connection.execute("PRAGMA foreign_keys").fetchone()[0]
    print("Foreign keys enabled:", enabled)

    schema_sql = Path("sql/schema.sql").read_text(encoding="utf-8")
    connection.executescript(f"BEGIN;\n{schema_sql}\nCOMMIT;")
    branch_count = connection.execute("SELECT COUNT(*) FROM branches").fetchone()[0]
    print("Branches:", branch_count)

    insert_sql = Path("sql/insert_sale.sql").read_text(encoding="utf-8")

    with connection:
        connection.execute("DELETE FROM sales")
        connection.executemany(insert_sql, sale_rows)

    loaded, total_units = connection.execute(
        "SELECT COUNT(*), COALESCE(SUM(total_units), 0) FROM sales"
    ).fetchone()
    print(f"Loaded: {loaded} | Total including tax: {Decimal(total_units) / 10_000:.4f}")
