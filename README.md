# Retail Sales ETL Pipeline

**Python · Pandas · SQL · SQLite · Pytest**

This pipeline combines retail transactions from two CSV files, validates
each invoice and loads the results into SQLite for seven SQL reports
across three store branches.

## Business Problem

A store manager wants to know which branch recorded the most sales.
Cash and electronic payments are recorded separately. Duplicate invoices,
missing totals and inconsistent payment labels can distort the comparison.

## Key Results

| Metric | Result |
|---|---:|
| Raw transaction records | 1,002 |
| Validated invoices | 1,000 |
| Duplicate copies removed | 2 |
| Missing totals recovered | 21 |
| Sales value recovered | 7,995.6030 |
| Total tax-inclusive sales | 322,966.7490 |
| SQL reports | 7 |

## Business Insights

### Branch performance

| Branch | Invoices | Tax-inclusive sales |
|---|---:|---:|
| 🥇 C | 328 | 110,568.7065 |
| 🥈 A | 340 | 106,200.3705 |
| 🥉 B | 332 | 106,197.6720 |

### How data cleaning affected sales rankings

![Branch sales for January to March 2019. The ranking changes from C, B, A to C, A, B after recovering 21 totals.](docs/branch-ranking.svg)

| Rank | Before recovery | After recovery |
|---:|---|---|
| 1 | Branch C | Branch C |
| 2 | Branch B | Branch A ↑ |
| 3 | Branch A | Branch B ↓ |

Both rankings exclude duplicate copies. The first uses the 979 invoices with
recorded totals. The second includes all 1,000 validated invoices.

**Key findings**

- Branch C generated the highest sales despite having the fewest transactions.
- Branch A handled the most purchases, with 340 invoices.
- Recovering 21 missing totals moved A ahead of B by just 2.6985.
- Food and beverages led product lines with 56,144.8440 in tax-inclusive sales
  and an average rating of 7.12 across 173 recorded ratings.

<details>
<summary>Reproduce the chart from the SQLite database</summary>

| Branch | Invoices | Sales before recovery | Recovered sales | Total sales |
|:---|---:|---:|---:|---:|
| C | 328 | 107,686.5510 | 2,882.1555 | 110,568.7065 |
| A | 340 | 102,295.1055 | 3,905.2650 | 106,200.3705 |
| B | 332 | 104,989.4895 | 1,208.1825 | 106,197.6720 |

After running the pipeline, use this query in `data/clean/retail_sales.db`.
Divide each sum by 10,000 for display. Sort by `original_units` for the left
side of the chart and `final_units` for the right, both in descending order.

```sql
SELECT branch_code, COUNT(*) AS invoices,
       SUM(total_units) FILTER (WHERE total_recovered = 0) AS original_units,
       SUM(total_units) FILTER (WHERE total_recovered = 1) AS recovered_units,
       SUM(total_units) AS final_units
FROM sales
GROUP BY branch_code
ORDER BY final_units DESC, branch_code;
```

</details>

## Technical Highlights

- Automated extraction, transformation and loading of cash and electronic payments.
- Invoice validation, duplicate removal and conflict detection.
- Exact monetary sums using decimal arithmetic and scaled integers.
- Source filenames and line numbers for tracing invoices back to the raw CSVs.
- Transactional database loading with rollback on failed inserts.
- Automated tests for data integrity and repeatable loads.

## Data quality checks

The pipeline accounted for **1,002 input rows** (345 cash and 657 electronic).
It removed one duplicate copy from each file and loaded **1,000 unique invoices**.
No rows failed validation or needed conflict review in this sample.

- **Missing totals.** At this dataset's 5% tax rate, the total including
  tax equals 21 times the tax. All 979 invoices with both values matched
  exactly. Only then did the cleaner fill 21 blanks and flag them with
  `total_recovered = 1`. A single mismatch disables recovery across both files.
- **Missing ratings.** Eight invoices had no rating. They still count
  toward sales. SQL averages use the 992 recorded ratings, and each product
  line shows its own rating count.
- **Traceability.** The [cleaner](src/Clean_sales.py) sends competing
  versions of an invoice ID to review and records the reasons for rejected
  rows. Each accepted invoice retains its source filename and line number.

## Run locally

Use Python 3.10 or later on Ubuntu or WSL with SQLite 3.37 or later for
[STRICT tables](https://www.sqlite.org/stricttables.html).
Both CSVs are included in [data/raw](data/raw/). Run these commands from the project root.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

The sample run prints `Loaded: 1000 | Total including tax: 322966.7490`,
followed by six summary reports. The seventh report writes 150 invoices
with ratings below 5 to `data/clean/low_rated_invoices.csv`.

## Pipeline overview

```mermaid
flowchart TD
    cash["cash_sales.csv"] --> clean["Clean, validate and combine invoices"]
    electronic["electronic_payments.csv"] --> clean

    clean -->|Accepted| accepted["accepted_sales.csv"]
    clean -->|Invalid| rejected["rejected_rows.csv"]
    clean -->|Conflicting IDs| conflicts["review_conflicts.csv"]

    accepted --> db[("SQLite: retail_sales.db")]
    db --> reports["Run SQL reports"]
    reports --> terminal["Six reports in the terminal"]
    reports --> low["low_rated_invoices.csv"]
```

The [loader](src/load_sales.py) converts decimal amounts to integers in
ten-thousandths to preserve precision when summing sales. It replaces the full
sales snapshot in one transaction. A failed insert rolls back the replacement.
Each run expects both files for the entire reporting period.

[Architecture decisions](docs/architecture.md) · [Database schema](sql/schema.sql) · [Pipeline entry point](main.py)

## SQL reports

| Business question | Query |
|---|---|
| How much did each branch sell, including tax? | [Sales by branch](sql/sales_by_branch.sql) |
| How did tax-inclusive sales change by calendar month? | [Monthly sales](sql/monthly_sales.sql) |
| How much did each product line sell, and how many scores support its average rating? | [Product-line sales and ratings](sql/product_line_sales.sql) |
| What share of each branch's invoices was paid in cash or electronically? | [Payment share](sql/payment_share_by_branch.sql) |
| Which product line led sales in each branch, with ties settled alphabetically? | [Top product line](sql/top_product_line_by_branch.sql) |
| How did the average tax-inclusive invoice compare for VIP and Regular purchases? | [Average invoice value](sql/average_invoice_by_customer_type.sql) |
| Which invoices received a recorded rating below 5? | [Low-rated invoices](sql/low_rated_invoices.sql) |

## Tests

```bash
.venv/bin/python -m pytest -q
```

The [GitHub Actions workflow](.github/workflows/pytest.yml) runs pytest on
pull requests and pushes to `main` with Python 3.10 and 3.12.
The [integration tests](tests/test_pipeline.py) run in temporary directories.
They check the chart figures, tax mismatches, rejected rows, conflicting
invoices and rollback after a failed insert. The [rerun test](tests/test_safe_rerun.py)
checks that loading the same input twice preserves the invoice count and total.

## Dataset source and modifications

The two practice files come from
[supermarket_sales.csv in deepakorani/Supermarket-Sales-Kaggle-Dataset](https://github.com/deepakorani/Supermarket-Sales-Kaggle-Dataset/blob/main/supermarket_sales.csv).
The data was split by payment type into `cash_sales.csv` for cash purchases
and `electronic_payments.csv` for credit card and e-wallet purchases.

Cleaning problems were added deliberately. Each file has one exact duplicate
row. The cash file also has blank totals and ratings. Payment labels include
`Paid`, `CC`, and ` Cash` (with a leading space). The pipeline preserves both
practice files unchanged in `data/raw/`.

Each accepted row represents one invoice. The files contain no customer ID,
so the reports count invoices.
