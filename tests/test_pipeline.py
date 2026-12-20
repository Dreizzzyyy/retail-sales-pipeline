"""Run the real pipeline in a temporary checkout, away from local reports."""

import csv
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project(tmp_path):
    # main.py locates its input and output directories relative to its own file.
    shutil.copy(ROOT / "main.py", tmp_path)
    for directory in ("src", "sql", "data/raw"):
        shutil.copytree(ROOT / directory, tmp_path / directory)
    return tmp_path


def run_pipeline(project):
    subprocess.run([sys.executable, "main.py"], cwd=project, check=True)
    return project / "data/clean"


def read_rows(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def test_sample_reconciles_and_matches_branch_results(project):
    clean = run_pipeline(project)
    assert len(read_rows(project / "data/raw/cash_sales.csv")) == 345
    assert len(read_rows(project / "data/raw/electronic_payments.csv")) == 657
    assert not read_rows(clean / "rejected_rows.csv")
    assert not read_rows(clean / "review_conflicts.csv")

    with closing(sqlite3.connect(clean / "retail_sales.db")) as db:
        # Money is stored in ten-thousandths. The two sums underpin the README chart.
        results = db.execute("""
            SELECT branch_code, COUNT(*), SUM(total_recovered),
                   SUM(total_units) FILTER (WHERE total_recovered = 0),
                   SUM(total_units)
            FROM sales
            GROUP BY branch_code
            ORDER BY branch_code
        """).fetchall()
        assert results == [
            ("A", 340, 9, 1_022_951_055, 1_062_003_705),
            ("B", 332, 5, 1_049_894_895, 1_061_976_720),
            ("C", 328, 7, 1_076_865_510, 1_105_687_065),
        ]
        assert db.execute("SELECT COUNT(rating) FROM sales").fetchone() == (992,)

    low_rated = read_rows(clean / "low_rated_invoices.csv")
    assert len(low_rated) == 150
    assert all(1 <= float(row["rating"]) < 5 for row in low_rated)


def test_invalid_rows_and_conflicting_versions_stay_out_of_sales(project):
    raw = project / "data/raw"
    header = (raw / "cash_sales.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    valid = "111-11-1111,1/1/2019,A,Regular,Male,Food and beverages,5,105,Cash,8"
    (raw / "cash_sales.csv").write_text(
        f"{header}\n{valid}\n{valid}\n"
        "222-22-2222,1/1/2019,A,Regular,Male,Food and beverages,5,105,Cash,11\n"
        "333-33-3333,1/1/2019,B,Regular,Male,Food and beverages,5,105,Cash,7\n",
        encoding="utf-8",
    )
    (raw / "electronic_payments.csv").write_text(
        f"{header}\n"
        "333-33-3333,1/1/2019,C,Regular,Male,Food and beverages,5,105,CC,7\n",
        encoding="utf-8",
    )

    clean = run_pipeline(project)
    with closing(sqlite3.connect(clean / "retail_sales.db")) as db:
        assert db.execute("SELECT invoice_id FROM sales").fetchall() == [("111-11-1111",)]

    (rejected,) = read_rows(clean / "rejected_rows.csv")
    assert rejected["invoice_id"] == "222-22-2222"
    assert "rating" in rejected["reason"]
    conflicts = read_rows(clean / "review_conflicts.csv")
    sources = [(r["invoice_id"], r["source_file"], r["source_row"]) for r in conflicts]
    assert sorted(sources) == [
        ("333-33-3333", "cash_sales.csv", "5"),
        ("333-33-3333", "electronic_payments.csv", "2"),
    ]


def test_tax_mismatch_in_other_file_blocks_recovery(project):
    raw = project / "data/raw"
    electronic = raw / "electronic_payments.csv"
    rows = read_rows(electronic)
    rows[0]["Total"] = "1.00"  # Deliberately inconsistent with the recorded tax.
    write_rows(electronic, rows)
    missing_ids = {
        row["Invoice ID"] for row in read_rows(raw / "cash_sales.csv") if not row["Total"]
    }
    assert len(missing_ids) == 21

    clean = run_pipeline(project)
    rejected = read_rows(clean / "rejected_rows.csv")
    assert {row["invoice_id"] for row in rejected} == missing_ids | {rows[0]["Invoice ID"]}
    with closing(sqlite3.connect(clean / "retail_sales.db")) as db:
        assert db.execute("SELECT COUNT(*), SUM(total_recovered) FROM sales").fetchone() == (
            978, 0
        )


def test_failed_replacement_preserves_previous_snapshot(project):
    clean = run_pipeline(project)
    database = clean / "retail_sales.db"
    with closing(sqlite3.connect(database)) as db:
        original = db.execute("SELECT * FROM sales ORDER BY invoice_id").fetchall()
    assert original

    # Fail on the second insert, after DELETE and a successful first insert.
    path = clean / "accepted_sales.csv"
    rows = read_rows(path)[:2]
    rows[1]["branch"] = "unknown"
    write_rows(path, rows)

    result = subprocess.run(
        [sys.executable, "src/load_sales.py"], cwd=project, capture_output=True, text=True
    )
    assert result.returncode != 0
    assert "FOREIGN KEY constraint failed" in result.stderr
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("SELECT * FROM sales ORDER BY invoice_id").fetchall() == original
