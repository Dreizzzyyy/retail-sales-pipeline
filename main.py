import logging
from pathlib import Path
import subprocess
import sys
import sqlite3
import pandas as pd
from contextlib import closing
from decimal import Decimal

def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s | %(message)s")
    logging.info("Starting retail sales pipeline")

    project = Path(__file__).resolve().parent
    (project / "data" / "clean").mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [sys.executable, project / "src" / "Clean_sales.py"],
        cwd=project,
        check=True,
    )
    logging.info("Cleaning complete")

    subprocess.run(
        [sys.executable, project / "src" / "load_sales.py"],
        cwd=project,
        check=True,
    )
    logging.info("SQLite load complete")

    query = (project / "sql" / "sales_by_branch.sql").read_text(encoding="utf-8")
    database = project / "data" / "clean" / "retail_sales.db"

    with closing(sqlite3.connect(database)) as db:
        logging.info("Sales by branch (including tax)")
        for branch, sales_units in db.execute(query):
            sales = Decimal(sales_units) / 10_000
            print(f"{branch}  {sales:,.4f}")
        
        monthly_query = (project / "sql" / "monthly_sales.sql").read_text(encoding="utf-8")
        logging.info("Monthly sales (including tax)")
        for month, sales_units in db.execute(monthly_query):
            sales = Decimal(sales_units) / 10_000
            print(f"{month}  {sales:,.4f}")

        product_query = (project / "sql" / "product_line_sales.sql").read_text(encoding="utf-8")
        logging.info("Sales (including tax) and ratings by product line")
        for product_line, sales_units, avg_rating, observed in db.execute(product_query):
            sales = Decimal(sales_units) / 10_000
            rating_text = "N/A" if avg_rating is None else f"{avg_rating:.2f}"
            print(f"{product_line} | Sales {sales:,.4f} | Avg rating {rating_text} | Ratings {observed}")

        payment_query = (project / "sql" / "payment_share_by_branch.sql").read_text(encoding="utf-8")
        logging.info("Payment share of invoices by branch")
        for branch, invoices, cash_pct, electronic_pct in db.execute(payment_query):
            print(f"{branch} | Invoices {invoices} | Cash {cash_pct:.2f}% | Electronic {electronic_pct:.2f}%")

        top_query = (project / "sql" / "top_product_line_by_branch.sql").read_text(encoding="utf-8")
        logging.info("Top product line by sales (including tax) per branch")
        for branch, product_line, sales_units in db.execute(top_query):
            sales = Decimal(sales_units) / 10_000
            print(f"{branch} | {product_line} | Sales {sales:,.4f}")

        customer_query = (project / "sql" / "average_invoice_by_customer_type.sql").read_text(encoding="utf-8")
        logging.info("Average invoice value (including tax) by customer type")
        for customer_type, invoice_count, avg_value in db.execute(customer_query):
            print(f"{customer_type} | Invoices {invoice_count} | Average invoice {avg_value:,.2f}")

        low_query = (project / "sql" / "low_rated_invoices.sql").read_text(encoding="utf-8")
        low_rated = pd.read_sql_query(low_query, db)
        report_path = database.parent / "low_rated_invoices.csv"
        low_rated.to_csv(report_path, index=False)
        logging.info("Invoices rated below 5: %d | Report: %s", len(low_rated), report_path.name)

if __name__ == "__main__":
    main()
