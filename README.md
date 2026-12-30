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

## Key Findings

The analysis covers **1,000 validated invoices** across three retail branches from January 1 through March 30, 2019, representing total tax-inclusive sales of **322,966.7490**.

### Branch performance

| Branch | Invoices | Total sales | Average invoice value |
|---|---:|---:|---:|
| C | 328 | 110,568.7065 | 337.10 |
| A | 340 | 106,200.3705 | 312.35 |
| B | 332 | 106,197.6720 | 319.87 |

**Branch C generated the highest sales despite recording the fewest transactions.** Its higher average invoice value explains how it outperformed branches with greater transaction volumes.

Average invoice values are calculated by dividing each branch's tax-inclusive sales by its invoice count, rounded to two decimal places.

[Sales by branch](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/sql/sales_by_branch.sql) · [Invoice counts by branch](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/sql/payment_share_by_branch.sql)

### Monthly sales trends

| Reporting period | Total sales |
|---|---:|
| January 2019 | 116,291.8680 |
| February 2019 | 97,219.3740 |
| March 1–30, 2019 | 109,455.5070 |

January recorded the highest sales during the observed period. Sales declined in February before recovering in March.

[View monthly sales query](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/sql/monthly_sales.sql)

### Product, payment and customer insights

| Business area | Key finding |
|---|---|
| Product performance | Food and beverages led sales with 56,144.8440 and an average rating of 7.12 across 173 recorded ratings. |
| Payment preferences | Electronic payments represented the majority of purchases across all three branches, ranging from 62.20% to 67.65%. |
| Customer spending | VIP invoices averaged 327.79, compared with 318.12 for Regular customers. |
| Customer ratings | 150 of the 992 rated invoices received a score below 5. |

### Business impact of data quality

A single duplicated transaction could have changed the branch sales rankings.

Invoice `303-96-2227`, worth 1,022.49, appeared twice in the electronic payments dataset on [line 368](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/data/raw/electronic_payments.csv?plain=1#L368) and [line 435](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/data/raw/electronic_payments.csv?plain=1#L435).

| Scenario | Branch A sales | Branch B sales | Second place |
|---|---:|---:|---|
| Duplicate included | 106,200.3705 | 107,220.1620 | Branch B |
| Duplicate removed | 106,200.3705 | 106,197.6720 | Branch A |

> [!IMPORTANT]
> Branch A finished only **2.6985** ahead of Branch B. Counting the duplicated transaction twice would have reversed their rankings, demonstrating how a single data quality issue can influence business performance comparisons.

[Explore all seven SQL reports](https://github.com/Dreizzzyyy/retail-sales-pipeline#sql-reports)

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

The pipeline validates individual transactions and reconciles incoming records before loading them into SQLite. An independent comparison against the original dataset also verified the accuracy of the recovered invoice totals.

### Automated Validation Rules

Each invoice must pass ten validation checks across six areas before acceptance.

| Validation area | Acceptance criteria |
|---|---|
| Invoice ID | Matches the `000-00-0000` format |
| Transaction date | Represents a valid calendar date |
| Invoice total | Greater than zero |
| Tax consistency | Total equals tax × 21 |
| Customer rating | Blank or numeric between 1 and 10 |
| Categorical fields | Branch, customer type, gender, payment method and product line match predefined values |

[Explore all ten validation rules](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/docs/pipeline-walkthrough.md#phase-6--data-validation)

### Row Reconciliation

The pipeline accounts for every received record across four processing outcomes.

| Outcome | Records | Handling |
|---|---:|---|
| Accepted invoices | 1,000 | Exported for SQLite loading |
| Duplicate copies | 2 | Removed to prevent double counting |
| Rejected records | 0 | Exported with failed validation checks |
| Invoice conflicts | 0 | Isolated for manual review |
| **Total accounted for** | **1,002** | **Matches the received input count** |

If the reconciliation fails, the pipeline raises a `ValueError` and stops before database loading.

### Independent Financial Verification

To evaluate the accuracy of the recovery process, an independent audit compared the final invoice totals against the [original supermarket sales dataset](https://github.com/deepakorani/Supermarket-Sales-Kaggle-Dataset/blob/0e11461b999b4a773ad05baf3b29ca7ccd33eca9/supermarket_sales.csv).

Invoices were matched by invoice ID, with monetary values compared at four-decimal precision.

| Verification metric | Result |
|---|---:|
| Original invoices | 1,000 |
| Validated invoices | 1,000 |
| Matching invoice totals | 1,000 |
| Financial discrepancies | 0 |
| Recovered invoice totals | 21 |
| Correctly recovered totals | 21 |
| Total recovered sales | 7,995.6030 |
| **Recovery accuracy on the supplied dataset** | **100%** |

> [!TIP]
> **Financial verification checkpoint**
>
> All 21 recovered invoice totals matched their original transaction amounts, preserving 7,995.6030 in tax-inclusive sales.

This independent verification was performed separately during the engineering review and is currently outside the automated pipeline.

### Current Validation Limitations

Row reconciliation confirms that every received record has been accounted for. It cannot independently establish whether the source files contain every expected transaction.

An incomplete dataset can therefore pass reconciliation while producing inaccurate business results.

[View validation implementation](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/src/Clean_sales.py#L173-L207) · [Explore engineering limitations and proposed improvements](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/IMPROVEMENTS.md)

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

- Git
- Python 3.10 or later with `venv`
- SQLite 3.37 or later within Python for `STRICT` table support
- Ubuntu or Windows Subsystem for Linux (WSL) for the commands below

**Verified execution environment**

| Component | Tested version |
|---|---|
| Python | 3.14.4 |
| SQLite | 3.46.1 |
| pandas | 3.1.2 |
| pytest | 9.2.0 |

These versions reflect a successful test run. The project dependencies are currently unpinned.

### Step 1 — Clone the Repository

```bash
git clone https://github.com/Dreizzzyyy/retail-sales-pipeline.git
cd retail-sales-pipeline
```

### Step 2 — Install Dependencies

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

### Step 3 — Execute the Pipeline

> [!WARNING]
> Each successful load replaces all existing records in the `sales` table. Verify that both input CSVs contain the complete intended dataset before rerunning. An incomplete batch can replace previously loaded sales.

```bash
.venv/bin/python main.py
```

### Expected Output

With the supplied datasets, the pipeline produces the following load summary.

```text
Loaded: 1000 | Total including tax: 322966.7490
```

Six SQL reports are displayed in the terminal. The seventh exports invoices with customer ratings below 5.

### Generated Files

All generated files are stored in `data/clean/`.

| File | Purpose | Records |
|---|---|---:|
| `accepted_sales.csv` | Validated invoices | 1,000 |
| `rejected_rows.csv` | Failed validation checks | 0 |
| `review_conflicts.csv` | Conflicting invoices | 0 |
| `low_rated_invoices.csv` | Invoices rated below 5 | 150 |
| `retail_sales.db` | SQLite reporting database | 1,000 sales |

### Rerun Verification

> [!TIP]
> **Reproducibility checkpoint**
>
> Two consecutive executions using the supplied datasets produced identical sales records, all four CSV exports and tax-inclusive sales of 322,966.7490.

The loader performs deletion and insertion within a single SQLite transaction. If an insertion fails, SQLite rolls back the transaction and preserves the previous sales records.

[View the SQLite loading implementation](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/src/load_sales.py)

## Unit and Integration Testing

The project uses `pytest` to verify individual business rules and repeatable SQLite loading through five unit tests and one integration test.

### Run the Tests

After installing the project dependencies, execute the following command from the project root.

```bash
.venv/bin/python -m pytest -q
```

The tests can run independently without executing the full pipeline.

**Verified test results**

```text
......                                                     [100%]
6 passed in 0.45s
```

### Unit Testing

Unit tests isolate individual transformation and validation rules using controlled inputs.

| Test scenario | Input | Expected result |
|---|---|---|
| [Payment standardization](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_payments.py) | `CC` in electronic payments | Converted to `Credit card` |
| [Missing-total recovery](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_money_rules.py) | Tax of 5 with a verified tax rule | Total recovered as 105 and flagged as recovered |
| [Missing rating](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_rating_rules.py) | Blank rating | Accepted |
| [Invalid rating](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_rating_rules.py) | Rating of 11 | Rejected |
| [Invoice conflict detection](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_invoice_rules.py) | Same valid invoice ID across two branches | Both records flagged as conflicts |

### Integration Testing

The integration test verifies that processing the same accepted invoice twice preserves the invoice count and sales total.

It performs four steps.

1. Creates a temporary project directory and copies the SQL files.
2. Generates a sample invoice with a tax-inclusive total of 105.
3. Executes the actual SQLite loader twice.
4. Queries the database after each execution to verify the invoice count and sales total.

| Verification metric | First load | Second load |
|---|---:|---:|
| Invoice count | 1 | 1 |
| Stored monetary units | 1,050,000 | 1,050,000 |
| Sales including tax | 105.0000 | 105.0000 |

> [!TIP]
> **Repeatable loading checkpoint**
>
> Both executions preserved the expected invoice count and sales total without accumulating duplicate transactions. The test uses a temporary SQLite database to protect the project's reporting database.

[View the integration test](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/tests/test_safe_rerun.py)

### Current Test Coverage Limitations

The automated test suite currently covers selected transformation rules and repeated SQLite loading.

The following scenarios remain outside automated test coverage.

- End-to-end pipeline execution using both source datasets.
- Database rollback following a failed insertion.
- Empty or incomplete input batches.
- SQL report accuracy.
- Complete coverage of all ten validation rules.

Full pipeline rerun verification is documented separately under [Local Setup and Pipeline Execution](#local-setup-and-pipeline-execution).

[View the complete test suite](https://github.com/Dreizzzyyy/retail-sales-pipeline/tree/main/tests)

## Engineering Limitations and Future Improvements

### Why Input Completeness Matters

The pipeline accounts for every received record. However, successful reconciliation alone cannot establish whether every expected transaction was supplied.

An independent comparison using the project's validated invoices demonstrates how incomplete payment data can change a business conclusion.

| Dataset analysed | Invoices | Highest-performing branch | Tax-inclusive sales of leading branch |
|---|---:|---|---:|
| Electronic payments only | 656 | Branch A | 72,419.1195 |
| Cash and electronic payments | 1,000 | Branch C | 110,568.7065 |

> [!IMPORTANT]
> **Business impact**
>
> Excluding cash transactions changes which branch appears to generate the highest sales. A store manager relying on incomplete reporting could incorrectly identify the strongest-performing branch.

### Recommended Engineering Priority

Introduce input completeness checks before replacing existing SQLite records. These checks should verify that both payment sources cover the expected reporting period and reconcile transaction counts against independently supplied figures when available.

Additional improvement opportunities include automated financial reconciliation, versioned database backups and recovery from reporting failures.

These enhancements remain proposed future work.

[Explore the complete engineering review and proposed improvements →](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/IMPROVEMENTS.md)
