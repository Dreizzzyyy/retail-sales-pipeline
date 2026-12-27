# Retail Sales ETL Pipeline

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=flat&logo=pandas&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-066B90?style=flat&logo=sqlite&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-475569?style=flat)
![pytest](https://img.shields.io/badge/pytest-176B87?style=flat&logo=pytest&logoColor=white)

Did the branch with the most purchases also have the highest sales including tax?

This Python pipeline uses pandas to combine cash and electronic sales from two practice CSV files, remove duplicate records, and verify the 5% tax rule before filling in missing totals. It loads one row per accepted invoice into SQLite and runs seven SQL reports covering three retail branches.

| Input rows | Invoices loaded | Missing totals recovered | SQL reports |
|:----------:|:---------------:|:------------------------:|:-----------:|
| 1,002 | 1,000 | 21 | 7 |

[Overview](#retail-sales-etl-pipeline) · [Architecture](#pipeline-overview) · [Engineering decisions](docs/architecture.md) · [SQL reports](#sql-reports) · [Getting started](#local-setup) · [Testing](#run-the-tests)

## Business problem

In this practice scenario, a store manager wants to compare branches A, B, and C from January through March 2019. Cash purchases appear in one file, while credit card and e-wallet purchases appear in another.

One e-wallet invoice at Branch B, `303-96-2227`, appears twice. Counting both copies would overstate the branch’s sales by 1,022.49. The cash file presents the opposite problem. Some invoices have a recorded tax amount but no total, so skipping them would understate sales.

### Business questions

- Which branch led in sales including tax, and which recorded the most purchases?
- How did sales change from month to month?
- Which product lines led in sales overall and at each branch?
- How did purchases at each branch split between cash and electronic payments?
- How did average invoice values compare between VIP and Regular customers?
- Which invoices received a rating below 5?

### Project objective

Count each accepted invoice once, flag recovered totals, and keep each sale traceable to its original file and row.

## Key findings

### Branch performance

**Branch A recorded the most purchases, while Branch C led in sales.** Despite recording 12 fewer invoices, C outsold A by 4,368.3360.

| Branch | Invoices | Sales including tax |
|---|---:|---:|
| C | 328 | 110,568.7065 |
| A | 340 | 106,200.3705 |
| B | 332 | 106,197.6720 |

[Sales by branch](sql/sales_by_branch.sql) · [Invoice counts by branch](sql/payment_share_by_branch.sql)

### Sales, payments, and ratings

- **Monthly sales** fell from 116,291.8680 in January to 97,219.3740 in February, then rose to 109,455.5070 in March.
- **Food and beverages** led all product lines with 56,144.8440 in sales including tax. Its average rating was 7.12 across 173 recorded ratings.
- **Electronic payments** accounted for most purchases at every branch, ranging from 62.20% at C to 67.65% at A.
- **VIP purchases** averaged 327.79 per invoice, compared with 318.12 for Regular purchases.
- **150 of the 992 rated invoices** received a score below 5.

### Why one duplicate mattered

Branch A finished just **2.6985** ahead of Branch B. The same 1,022.49 payment appears on [line 368](data/raw/electronic_payments.csv?plain=1#L368) and [line 435](data/raw/electronic_payments.csv?plain=1#L435) under invoice `303-96-2227`. The pipeline counted it once.

Counting that payment twice would have raised Branch B’s sales to **107,220.1620**, moving it ahead of Branch A into second place.

[Explore all seven SQL reports](#sql-reports)

## Dataset source and modifications

The two practice files were adapted from
[supermarket_sales.csv in deepakorani/Supermarket-Sales-Kaggle-Dataset](https://github.com/deepakorani/Supermarket-Sales-Kaggle-Dataset/blob/main/supermarket_sales.csv).
The data was split by payment type into `cash_sales.csv` for cash purchases
and `electronic_payments.csv` for credit card and e-wallet purchases.

Cleaning problems were added deliberately. Each file has one exact duplicate
row. The cash file also has blank totals and ratings. Payment labels include
`Paid`, `CC`, and ` Cash` (with a leading space). The pipeline preserves both
practice files unchanged in `data/raw/`.

Each accepted row represents one invoice. The files contain no customer ID,
so the reports count invoices.

## Pipeline overview

`main.py` runs the pipeline from raw files through reporting.
The cleaner counts and removes exact duplicate copies before loading.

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

See the [architecture decisions](docs/architecture.md) for the tax-recovery
rule, the treatment of missing ratings, and how the SQLite load handles reruns.

## Local setup

Use Python 3.10 or later on Ubuntu/WSL. Python's SQLite library must
support [STRICT tables](https://www.sqlite.org/stricttables.html)
(SQLite 3.37 or later).

From the project root, create the virtual environment and install the dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## Run the pipeline

Place `cash_sales.csv` and `electronic_payments.csv` in `data/raw/`.
From the project root, run:

```bash
.venv/bin/python main.py
```

With the supplied practice files, the load summary reads
`Loaded: 1000 | Total including tax: 322966.7490`.

The pipeline writes the SQLite database to `data/clean/retail_sales.db`,
prints six summary reports in the terminal, and saves invoices with a
recorded rating below 5 to `data/clean/low_rated_invoices.csv`.

## Verified row counts

The pipeline read 345 rows from `cash_sales.csv` and 657 from
`electronic_payments.csv`, for 1,002 input rows.

| Outcome | Rows |
|---|---:|
| Accepted and loaded into SQLite | 1,000 |
| Duplicate copies removed | 2 |
| Rejected for invalid values | 0 |
| Sent for invoice ID conflict review | 0 |
| **Total accounted for** | **1,002** |

Each input file contained one duplicate copy. Among the 1,000 accepted
invoices, 21 had a missing total recovered from verified tax data.
Eight had a missing rating, leaving 992 observed ratings.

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

## Run the tests

From the project root, run the six tests with the same environment as the pipeline.

```bash
.venv/bin/python -m pytest -q
```

The tests cover payment labels, total recovery, blank and out-of-range
ratings, conflicting invoice IDs, and loading the same input twice.
The rerun test uses a temporary SQLite database and checks both the invoice
count and the tax-inclusive sales total after each load.
