from contextlib import closing
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys

import pandas as pd


def test_rerun_keeps_invoice_count_and_total(tmp_path):
    # Arrange one invoice in a temporary project folder
    project = Path(__file__).resolve().parents[1]
    shutil.copytree(project / "sql", tmp_path / "sql")
    clean = tmp_path / "data" / "clean"
    clean.mkdir(parents=True)

    invoice = pd.DataFrame([{
        "invoice_id": "123-45-6789", "sale_date": "2019-01-01", "branch": "A",
        "customer_type": "Regular", "gender": "Female", "product_line": "Food and beverages",
        "payment": "Cash", "tax_5_percent_value": "5", "total_value": "105",
        "rating_value": "", "total_recovered": False,
        "source_file": "cash_sales.csv", "source_row": 2,
    }])
    invoice.to_csv(clean / "accepted_sales.csv", index=False)

    # Run the real loader and check SQLite after each run
    for _ in range(2):
        subprocess.run([sys.executable, project / "src/load_sales.py"], cwd=tmp_path, check=True)
        with closing(sqlite3.connect(clean / "retail_sales.db")) as db:
            result = db.execute("SELECT COUNT(*), SUM(total_units) FROM sales").fetchone()
        assert result == (1, 1_050_000)

        