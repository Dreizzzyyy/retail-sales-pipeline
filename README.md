# Retail Sales ETL Pipeline

![Python](https://img.shields.io/badge/Python-3776AB?style=flat&logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=flat&logo=pandas&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-066B90?style=flat&logo=sqlite&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-475569?style=flat)
![pytest](https://img.shields.io/badge/pytest-176B87?style=flat&logo=pytest&logoColor=white)

**Did the branch with the most purchases also generate the highest sales?**

Branch A recorded the most purchases with 340 invoices. Branch C generated the highest tax-inclusive sales of **110,568.7065**, exceeding Branch A by 4,368.3360 despite recording 12 fewer purchases.

This end-to-end batch ETL pipeline processes retail transactions from two CSV sources using Python and pandas. It standardizes payment methods, removes duplicate transactions, verifies financial relationships, recovers missing invoice totals and loads validated records into SQLite for SQL-based reporting.

| Raw records | Invoices loaded | Totals recovered | SQL reports | Tests passed |
|:---:|:---:|:---:|:---:|:---:|
| 1,002 | 1,000 | 21 | 7 | 6/6 |

### Quick Navigation

[Key Findings](https://github.com/Dreizzzyyy/retail-sales-pipeline#key-findings) · [Architecture](https://github.com/Dreizzzyyy/retail-sales-pipeline#pipeline-architecture) · [Pipeline Walkthrough](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/docs/pipeline-walkthrough.md) · [Data Model](https://github.com/Dreizzzyyy/retail-sales-pipeline#data-model) · [Validation](https://github.com/Dreizzzyyy/retail-sales-pipeline#data-validation-and-reconciliation) · [SQL Reports](https://github.com/Dreizzzyyy/retail-sales-pipeline#sql-reports) · [Run Locally](https://github.com/Dreizzzyyy/retail-sales-pipeline#local-setup-and-pipeline-execution) · [Testing](https://github.com/Dreizzzyyy/retail-sales-pipeline#unit-and-integration-testing) · [Engineering Review & Improvements](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/IMPROVEMENTS.md)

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

## Pipeline Architecture

This project implements a local ETL pipeline using Python, pandas, and SQLite. It processes raw retail sales files, validates invoice records, and generates SQL reports for business analysis.

The diagram below uses the Bronze, Silver, and Gold terminology from the [Medallion Architecture pattern](https://docs.databricks.com/aws/en/lakehouse/medallion) to illustrate how data quality and usability improve throughout the pipeline.

> [!NOTE]
> The medallion terminology is used as a conceptual representation of the data flow. The current implementation does not maintain three dedicated storage layers. Raw data remains in CSV files, validated invoices are stored in SQLite, and business reports are generated directly through SQL queries.

![Retail Sales ETL Pipeline](docs/images/retail-sales-etl-pipeline.png)

### How the pipeline maps to the medallion pattern

| Conceptual layer | Purpose | Actual implementation |
|---|---|---|
| 🟤 Bronze — Raw | Preserve source data | Original CSV files stored in `data/raw/` |
| ⚪ Silver — Validated | Clean, standardize and validate records | Python and pandas transformations, accepted invoice exports and SQLite tables |
| 🟡 Gold — Reporting | Produce business-ready insights | Six SQL reports displayed in the terminal and one CSV report |

The reporting stage queries validated invoices directly from SQLite. Dedicated Gold tables, analytical views, and a separate Bronze ingestion process are outside the current implementation.

The complete workflow is coordinated by `main.py`, which executes cleaning, database loading, and reporting in sequence.

## Technology stack

| Technology | Role in the pipeline | Implementation |
|---|---|---|
| Python | Runs cleaning, loading, and reporting in order | [Entry point](main.py) |
| pandas | Combines the CSVs, removes duplicate copies, and checks invoice fields | [Sales cleaner](src/Clean_sales.py) |
| SQLite | Stores invoices and enforces branch references and unique invoice IDs | [Schema](sql/schema.sql) · [Loader](src/load_sales.py) |
| SQL | Produces six summaries and lists invoices rated below 5 | [Query files](sql/) |
| pytest | Tests invoice rules and checks that rerunning the loader preserves counts and totals | [Tests](tests/) |

### Why these tools fit the data

- **pandas** stacks the cash and electronic sales records because both files share the same columns. Each invoice keeps its source filename and line number for review.
- **`Decimal`** lets the cleaner check the 5% tax calculation exactly. The loader converts amounts to integer units of 0.0001 so SQLite can sum them without losing precision.
- **SQLite** keeps the database in one local file. The loader replaces the sales records in a single transaction, so a failed insert leaves the previous records intact.

<details>
<summary>Supporting Python standard library modules</summary>

- `csv` reads records and tracks where each one starts in the source file.
- `re` checks invoice IDs against the `NNN-NN-NNNN` pattern, where each `N` is a digit.
- `pathlib` locates scripts, SQL files, and report destinations.
- `subprocess` runs the cleaner and loader and stops the pipeline if either fails.
- `sqlite3` connects Python to SQLite and executes the SQL statements.
- `logging` records pipeline progress and the number of invoices rated below 5.

</details>

## Dataset and data quality

### Dataset source

The practice files are adapted from [`supermarket_sales.csv` in deepakorani/Supermarket-Sales-Kaggle-Dataset](https://github.com/deepakorani/Supermarket-Sales-Kaggle-Dataset/blob/0e11461b999b4a773ad05baf3b29ca7ccd33eca9/supermarket_sales.csv). The source contains 1,000 invoices and 17 columns. Each accepted invoice represents one purchase. The files contain no customer ID, so the reports cannot count distinct shoppers.

### Dataset preparation

The two practice files retain 10 of the 17 source columns and group purchases by payment method. The customer labels changed from `Member` to `VIP` and from `Normal` to `Regular`.

Duplicate rows, missing totals, blank ratings, and inconsistent payment labels were added deliberately when preparing the practice files. [`main.py`](main.py) starts with those files and leaves them unchanged.

### Raw data overview

Both files cover January 1 through March 30, 2019, across branches A, B, and C. No invoice ID appears in both files.

| Input file | Payment methods | Raw rows | Unique invoices |
|---|---|---:|---:|
| [`cash_sales.csv`](data/raw/cash_sales.csv) | Cash | 345 | 344 |
| [`electronic_payments.csv`](data/raw/electronic_payments.csv) | Credit card and e-wallet | 657 | 656 |
| **Total** | | **1,002** | **1,000** |

<details>
<summary>Data dictionary for all 10 input columns</summary>

| Column | Meaning | Format or expected values |
|---|---|---|
| `Invoice ID` | Purchase identifier | Three groups of 3, 2, and 4 digits, such as `849-09-3807` |
| `Date` | Purchase date | Month/day/year |
| `Branch` | Store code | `A`, `B`, or `C` |
| `Customer type` | Customer category | `VIP` or `Regular` |
| `Gender` | Gender recorded in the dataset | `Female` or `Male` |
| `Product line` | Merchandise category | One of six categories, such as `Fashion accessories` |
| `Tax 5%` | Tax charged on the purchase | Positive decimal amount |
| `Total` | Invoice amount including tax | Positive decimal amount, blank on some cash records |
| `Payment` | Payment method | `Cash`, `Credit card`, or `Ewallet` after cleaning |
| `Rating` | Recorded customer score | 1 through 10, or blank if no score was recorded |

</details>

### Data quality assessment

After [local setup](#local-setup-and-pipeline-execution), run [`Profile_raw.py`](src/Profile_raw.py) separately from the project root to inspect the inputs before cleaning.

```bash
.venv/bin/python src/Profile_raw.py
```

| Issue | Observed in the raw files | Potential impact |
|---|---|---|
| Exact duplicates | One extra copy per file | Counting a purchase twice inflates sales. |
| Missing totals | 22 cash rows | Skipping these purchases understates sales. |
| Missing ratings | 8 cash rows | Treating blanks as zero lowers average ratings. |
| Inconsistent payment labels | 32 rows (10 `Paid`, 10 `Cash` with a leading space, and 12 `CC`) | Grouping by raw labels splits a single payment method across categories. |

**Why do 22 blank totals lead to 21 recoveries?** Cash invoice `849-09-3807` appears on [line 184](data/raw/cash_sales.csv?plain=1#L184) and [line 224](data/raw/cash_sales.csv?plain=1#L224) with the same blank total. Removing the extra copy leaves 21 distinct invoices with missing totals.

## Pipeline Walkthrough

How does a duplicated invoice with a missing sales total become a validated database record?

Invoice `849-09-3807` demonstrates how the pipeline handles duplicate removal, missing-value recovery, monetary precision, and data traceability.

### Following an invoice through the pipeline

| Processing stage | Result |
|---|---|
| Source file | `cash_sales.csv` |
| Original records | [Line 184](data/raw/cash_sales.csv?plain=1#L184) and [Line 224](data/raw/cash_sales.csv?plain=1#L224) |
| Branch | A |
| Original invoice total | Missing |
| Recorded tax | 30.919 |
| Duplicate removal | One record retained |
| Recovered total | 649.2990 |
| SQLite stored value | `6492990` |
| Recovery flag | `total_recovered = 1` |
| Reporting | Counted once in Branch A's sales |

### How the missing total was recovered

The pipeline verified the relationship between tax and total amounts across 979 complete invoices before recovering missing values.

At a 5% tax rate, the pre-tax amount is 20 times the recorded tax.

```text
Recorded tax          = 30.919
Pre-tax amount        = 30.919 × 20
                      = 618.380

Total including tax   = 618.380 + 30.919
                      = 649.299
```

The loader stores the amount in ten-thousandths of a currency unit to preserve monetary precision. It also retains the original source filename and line number so the transaction can be traced back to the raw dataset.

> [!TIP]
> **Processing checkpoint**
>
> Two raw records became one validated invoice, contributing exactly 649.2990 to Branch A's reported sales.

[Follow the code in the pipeline walkthrough](docs/pipeline-walkthrough.md)

## Data Model

The pipeline uses a relational SQLite database consisting of two tables. Each accepted invoice is stored as a single sales record associated with a retail branch.

### Entity Relationship Diagram

```mermaid
erDiagram
    branches ||..o{ sales : records

    branches {
        TEXT branch_code PK
    }

    sales {
        TEXT invoice_id PK
        TEXT sale_date
        TEXT branch_code FK
        TEXT customer_type
        TEXT gender
        TEXT product_line
        TEXT payment
        INTEGER tax_units
        INTEGER total_units
        REAL rating
        INTEGER total_recovered
        TEXT source_file
        INTEGER source_row
    }
```

### Table Overview

| Table | Purpose | Primary key | Records |
|---|---|---|---:|
| `branches` | Stores retail branch codes | `branch_code` | 3 |
| `sales` | Stores validated invoice-level transactions | `invoice_id` | 1,000 |

Record counts reflect the supplied practice dataset.

### Relationships

- One branch can have zero or more sales.
- Each sale belongs to exactly one branch.
- The `branch_code` foreign key maintains referential integrity between both tables.

### Data Integrity

| Constraint | Purpose |
|---|---|
| `PRIMARY KEY` | Prevent duplicate invoice IDs |
| `FOREIGN KEY` | Prevent sales from referencing nonexistent branches |
| `NOT NULL` | Enforce required fields |
| `CHECK` | Enforce financial relationships, rating ranges and recovery flags |
| `STRICT` | Enforce SQLite data types in the sales table |

[View the complete SQL schema](sql/schema.sql)

## Data Validation and Reconciliation

Before loading invoices into SQLite, the pipeline validates transaction details, checks financial consistency and accounts for every input row. These safeguards help prevent inaccurate sales figures, misleading rating averages and unexpected record loss.

### Validation Rules

Each invoice must pass ten validation checks across six areas before it can be accepted.

| Validation area | Acceptance criteria | Business purpose |
|---|---|---|
| Invoice ID | Matches the `000-00-0000` format | Maintain consistent transaction identification |
| Transaction date | Represents a valid calendar date | Support accurate monthly sales reporting |
| Invoice total | Greater than zero | Prevent invalid sales amounts from entering reports |
| Tax consistency | Total equals tax × 21 | Detect inconsistencies between recorded tax and invoice totals |
| Customer rating | Blank or numeric between 1 and 10 | Retain valid sales without distorting rating averages |
| Categorical fields | Branch, customer type, gender, payment method and product line match predefined values | Maintain consistent grouping across business reports |

### Row Reconciliation

The pipeline reads 345 rows from `cash_sales.csv` and 657 rows from `electronic_payments.csv`, producing **1,002 input records**.

After removing duplicate copies, the pipeline separates invoices with conflicting details from records that fail validation. Every input row must belong to one of four outcomes.

| Outcome | Rows | Handling |
|---|---:|---|
| Accepted invoices | 1,000 | Written to `accepted_sales.csv` for SQLite loading |
| Duplicate copies | 2 | Removed to prevent double counting |
| Rejected records | 0 | Written to `rejected_rows.csv` with the failed validation checks |
| Invoice conflicts | 0 | Written to `review_conflicts.csv` with source details and a reason for review |
| **Total accounted for** | **1,002** | **Matches the original input count** |

### Reconciliation Checkpoint

The pipeline compares the original input count against the sum of all four outcomes.

```text
Raw records = Accepted + Duplicates + Rejected + Conflicts

      1,002 = 1,000    + 2          + 0        + 0
```

If the counts differ, the pipeline raises a `ValueError` and stops before loading invoices into SQLite.

Among the 1,000 accepted invoices, **21 missing totals were recovered** using the verified tax relationship. Eight invoices retained a missing rating, leaving **992 recorded ratings** available for analysis.

> [!IMPORTANT]
> All 1,002 input records were accounted for, with no unexplained record loss. Only the 1,000 accepted invoices were loaded into SQLite.

[View the validation implementation](src/Clean_sales.py#L127-L207) · [Explore the detailed pipeline walkthrough](docs/pipeline-walkthrough.md#phase-6--data-validation)

## SQL Reports

The pipeline executes seven SQL queries against the validated SQLite database to answer business questions about sales performance, customer spending, payment preferences and customer ratings.

All sales amounts include tax. Rating averages are calculated using recorded ratings only.

| Business question | SQL query |
|---|---|
| Which branch generates the highest total sales? | [Sales by branch](sql/sales_by_branch.sql) |
| How do total sales change from month to month? | [Monthly sales](sql/monthly_sales.sql) |
| How do product lines compare in total sales, average ratings and recorded rating counts? | [Product line performance](sql/product_line_sales.sql) |
| What percentage of invoices are paid by cash or electronic payment at each branch? | [Payment share by branch](sql/payment_share_by_branch.sql) |
| Which product line generates the highest sales in each branch? | [Top product line by branch](sql/top_product_line_by_branch.sql) |
| How does average invoice value differ between regular and VIP customers? | [Average invoice value by customer type](sql/average_invoice_by_customer_type.sql) |
| Which invoices received a customer rating below 5? | [Low-rated invoices](sql/low_rated_invoices.sql) |

[Explore the SQL reporting implementation](docs/pipeline-walkthrough.md#phase-10--sql-reporting)

## Local Setup and Pipeline Execution

The pipeline runs locally using Python and SQLite. Both source datasets are included in the repository.

### Prerequisites

- Python 3.10 or later
- Python's SQLite library with version 3.37 or later to support `STRICT` tables
- Ubuntu or Windows Subsystem for Linux (WSL) for the commands below

### Initial Setup

If you already have a local copy of the repository, open its project directory and skip the cloning step.

```bash
git clone https://github.com/Dreizzzyyy/retail-sales-pipeline.git
cd retail-sales-pipeline
```

Create a virtual environment and install the project dependencies.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### First Run

Execute the pipeline from the project root.

```bash
.venv/bin/python main.py
```

The pipeline cleans and validates both datasets, loads accepted invoices into SQLite and executes seven SQL reports.

With the supplied datasets, the expected load summary is:

```text
Loaded: 1000 | Total including tax: 322966.7490
```

The SQLite database is saved to `data/clean/retail_sales.db`. Six reports are displayed in the terminal, and invoices rated below 5 are exported to `data/clean/low_rated_invoices.csv`.

### Subsequent Runs

Run the same command without repeating the initial setup.

```bash
.venv/bin/python main.py
```

The loader replaces existing sales records within a single SQLite transaction. If an insertion fails, the transaction rolls back to preserve the previous sales records.

### Rerun Verification

The pipeline was executed twice using the same input files.

| Execution | Loaded invoices | Total sales including tax |
|---|---:|---:|
| First run | 1,000 | 322,966.7490 |
| Second run | 1,000 | 322,966.7490 |

> [!NOTE]
> Both executions produced identical invoice counts and sales totals. Reprocessing the same input files did not accumulate duplicate transactions.

[View the SQLite loading implementation](src/load_sales.py)

## Unit and Integration Testing

The project uses `pytest` to verify data transformation rules, detect invalid inputs and confirm that repeated database loads preserve invoice counts and sales totals.

### Test Coverage

The test suite contains five unit tests and one integration test.

- **Unit tests** verify individual functions using controlled inputs and expected outputs.
- **Integration testing** verifies how the SQLite loader interacts with a temporary database.

| Test scenario | Test type | Expected behaviour |
|---|---|---|
| [Payment standardization](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_payments.py) | Unit | Convert `CC` to `Credit card` |
| [Missing-total recovery](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_money_rules.py) | Unit | Recover an invoice total of 105 from a tax amount of 5 when the tax rule is verified |
| [Missing rating](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_rating_rules.py) | Unit | Accept a blank rating |
| [Invalid rating](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_rating_rules.py) | Unit | Reject a rating of 11, which exceeds the permitted range of 1–10 |
| [Invoice conflict detection](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_invoice_rules.py) | Unit | Flag both versions of an invoice with the same ID but different transaction details |
| [Repeated SQLite loading](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_safe_rerun.py) | Integration | Preserve the invoice count and total sales amount after loading the same input twice |

### Run the Tests

```bash
.venv/bin/python -m pytest -q
```

### Test Results

| Test type | Passed | Failed |
|---|---:|---:|
| Unit tests | 5 | 0 |
| Integration tests | 1 | 0 |
| **Total** | **6** | **0** |

> [!NOTE]
> The integration test uses a single sample invoice and a temporary SQLite database to verify repeatable loading without affecting the project's reporting database.

[View the complete test suite](https://github.com/Dreizzzyyy/retail-sales-pipeline/tree/main/tests)
