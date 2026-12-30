# Retail sales pipeline walkthrough

[Project overview](../README.md) · [Run the pipeline](../README.md#local-setup-and-pipeline-execution) · [Architecture decisions](architecture.md)

## Phase 1 — Data ingestion and source tracking

### 1.1 Objective

Read each invoice as it appears in the CSV and record where it came from. If two copies of a sale have identical values, their file and line numbers let a reviewer locate each copy.

### 1.2 Input files

[`main.py`](../main.py#L14-L22) starts the cleaner from the project root. The [file loop](../src/Clean_sales.py#L75-L78) calls `read_sales()` once per file, starting with cash sales. The cleaner processes each file separately before combining the records later.

| File | Payment methods | Data rows | Input columns |
|---|---|---:|---:|
| [`cash_sales.csv`](../data/raw/cash_sales.csv) | Cash | 345 | 10 |
| [`electronic_payments.csv`](../data/raw/electronic_payments.csv) | Credit card and e-wallet | 657 | 10 |

### 1.3 Implementation

The [`read_sales()` function](../src/Clean_sales.py#L11-L27) uses Python’s `csv` module to read records and pandas to build a table in memory.

```python
def read_sales(filename):
    records = []
    source_rows = []
    with open(f"data/raw/{filename}", encoding="utf-8-sig", newline="") as source:
        reader = csv.reader(source)
        headers = next(reader)
        start_line = reader.line_num + 1
        for record in reader:
            if record:
                records.append(record)
                source_rows.append(start_line)
            start_line = reader.line_num + 1

    sales = pd.DataFrame(records, columns=headers, dtype=str)
    sales["source_file"] = filename
    sales["source_row"] = source_rows
    return sales
```

### 1.4 How it works

1. Open the file under `data/raw/`. The `utf-8-sig` encoding handles a UTF-8 byte order mark if present, and `newline=""` lets the CSV reader handle line breaks.
2. Read the header with `next(reader)`. It supplies the column names and counts as line 1.
3. Save each nonempty record and its starting line in matching positions in `records` and `source_rows`. After each read, advance `start_line` to the next physical line.
4. Build a DataFrame from the ten input fields. Add `source_file` and `source_row`, then return the DataFrame to the cleaner.

### 1.5 Engineering decisions

- **Keep the raw values as text.** With `dtype=str`, a blank total stays an empty string. Later validation can distinguish a missing value from an entry that contains unreadable text.
- **Record the starting line before reading each row.** A quoted CSV field can span multiple lines. The reader’s line counter advances to the end of the record, so the saved starting line points to its first line even in that case.
- **Keep the inputs intact.** The function opens each file for reading and adds tracking columns only to the in-memory table. The original rows remain available for comparison.

### 1.6 Trace an invoice to its source

The [README invoice example](../README.md#pipeline-walkthrough) follows cash invoice `849-09-3807`. At ingestion, both copies still have a blank total. The table shows five of the twelve fields returned by `read_sales()`.

| Invoice ID | Tax 5% | Total | source_file | source_row |
|---|---:|---|---|---:|
| `849-09-3807` | 30.919 | Blank | `cash_sales.csv` | [184](../data/raw/cash_sales.csv?plain=1#L184) |
| `849-09-3807` | 30.919 | Blank | `cash_sales.csv` | [224](../data/raw/cash_sales.csv?plain=1#L224) |

All ten business fields match. Only `source_row` differs, which explains why the [duplicate check](../src/Clean_sales.py#L81-L84) excludes the tracking columns.

### 1.7 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** The cash DataFrame contained 345 rows and the electronic payments DataFrame contained 657. Each had 12 columns, including both tracking fields. All **1,002 input records** retained their original field values, and both CSV files remained unchanged.
>
> These counts describe the sample run. The reader does not enforce a fixed row count.

## Phase 2 — Payment standardization

### 2.1 Objective

Give each payment method a consistent label before comparing invoices or calculating payment shares. Keep every row and its source information intact.

### 2.2 Inconsistent labels

The cash file contains three labels for cash purchases. Alongside `Cash`, [line 48](../data/raw/cash_sales.csv?plain=1#L48) has a leading space and [line 53](../data/raw/cash_sales.csv?plain=1#L53) uses `Paid`. In the electronic payments file, [line 18](../data/raw/electronic_payments.csv?plain=1#L18) uses `CC` for a credit card purchase.

### 2.3 Implementation

The [cleaner](../src/Clean_sales.py#L75-L79) passes each file’s `Payment` column and filename to [`standardize_payment()`](../src/payment_rules.py#L1-L7).

```python
payment_aliases = {
    "cash_sales.csv": {"Paid": "Cash"},
    "electronic_payments.csv": {"CC": "Credit card"},
}

def standardize_payment(values, filename):
    return values.str.strip().replace(payment_aliases[filename])
```

### 2.4 How it works

1. `str.strip()` removes leading and trailing whitespace.
2. `payment_aliases[filename]` selects the replacements for the current file.
3. `replace()` applies those replacements. The cleaner assigns the result back to `Payment`.

### 2.5 Engineering decisions

**Use the filename as context.** The word `Paid` alone says nothing about the payment method. Only the cash file maps it to `Cash`. Unrecognized labels remain available for [category validation](../src/Clean_sales.py#L146-L149).

**Standardize before comparing rows.** The duplicate check includes `Payment`. A leading space could otherwise make two copies of the same invoice look different.

### 2.6 Before and after

| Payment label | Before | After |
|---|---:|---:|
| `Cash` | 325 | 345 |
| `Cash` with a leading space | 10 | 0 |
| `Paid` | 10 | 0 |
| `Credit card` | 299 | 311 |
| `CC` | 12 | 0 |
| `Ewallet` | 346 | 346 |
| **Total rows** | **1,002** | **1,002** |

### 2.7 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** Standardization changed 32 labels and reduced six distinct values to three payment methods. All 1,002 rows remained. Both copies of invoice `849-09-3807` still show `Cash` on lines 184 and 224.
>
> The [payment unit test](../tests/test_payments.py#L5-L8) checks the `CC` to `Credit card` conversion. The counts above come from running the function on both files.

## Phase 3 — Duplicate removal

### 3.1 Objective

Count each sale once while preserving competing versions of an invoice for review. The cleaner checks each file separately after standardizing payment labels.

### 3.2 Identifying duplicate records

Cash invoice `849-09-3807` appears twice. Both rows have the same invoice ID, a tax amount of `30.919`, and a blank total. The other seven business fields also match. Only the source line differs.

### 3.3 Implementation

The [duplicate removal step](../src/Clean_sales.py#L81-L88) runs inside the file loop.

```python
business_field = sales.columns.drop(["source_file", "source_row"]).tolist()
rows_before = len(sales)
sales = sales.drop_duplicates(subset=business_field, keep="first")
removed = rows_before - len(sales)
raw_rows += rows_before
within_file_copies += removed
```

### 3.4 How it works

1. Build a list of the ten business columns. Excluding `source_file` and `source_row` from this list leaves both columns on the retained records.
2. Compare the ten fields using `drop_duplicates()`. With `keep="first"`, pandas retains the first matching row in file order.
3. Subtract the remaining row count from the original count. Add the difference to the running count of removed copies.

### 3.5 Engineering decisions

Including the source line in the comparison would make every copy look unique. Comparing only invoice IDs could discard a genuine disagreement, such as two branches claiming the same sale.

| Records compared | Pipeline behavior |
|---|---|
| All ten fields match within a file | Keep the first row and remove subsequent copies. |
| Same valid invoice ID, different details | Keep both at this stage. The [later conflict check](../src/Clean_sales.py#L155-L168) sends competing versions to `review_conflicts.csv`. |
| Different invoice IDs | Keep both for further processing. |

### 3.6 Before and after

The line numbers link to the original CSVs. The cleaner removes copies only from the in-memory tables.

| Source file | Invoice ID | Line kept | Line skipped | Rows before | Rows after |
|---|---|---:|---:|---:|---:|
| `cash_sales.csv` | `849-09-3807` | [184](../data/raw/cash_sales.csv?plain=1#L184) | [224](../data/raw/cash_sales.csv?plain=1#L224) | 345 | 344 |
| `electronic_payments.csv` | `303-96-2227` | [368](../data/raw/electronic_payments.csv?plain=1#L368) | [435](../data/raw/electronic_payments.csv?plain=1#L435) | 657 | 656 |

### 3.7 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** Removing two copies left **1,000 of 1,002 rows**. All retained rows kept their original filename and line number. The cash DataFrame now has 21 blank totals instead of 22 because both copies of `849-09-3807` had a blank total.
>
> The [invoice conflict test](../tests/test_invoice_rules.py#L5-L15) checks that both versions of a conflicting invoice are flagged. The duplicate counts above come from processing the supplied CSVs.

## Phase 4 — Data type conversion

### 4.1 Objective

Prepare dates, ratings, and monetary values for validation while preserving the original text. A blank total and an unreadable total both produce a missing value, but only the blank can qualify for recovery.

### 4.2 Original data types

The ten input fields enter the cleaner as strings. After removing duplicate copies, the [cleaner normalizes column names](../src/Clean_sales.py#L90-L95) and stores converted values in new columns. For example, `Tax 5%` becomes `tax_5_percent`, and its numeric value goes into `tax_5_percent_value`.

### 4.3 Date parsing and standardization

[`parse_sale_dates()`](../src/Clean_sales.py#L44-L45) reads dates in month/day/year order. Unparseable dates become `NaT` (a missing date), so `date_valid` is false. Valid dates become `YYYY-MM-DD` strings in `sale_date`.

```python
parsed_date = parse_sale_dates(sales["date"])
sales["sale_date"] = parsed_date.dt.strftime("%Y-%m-%d")
sales["date_valid"] = parsed_date.notna()
```

### 4.4 Rating conversion

The [rating parser](../src/Clean_sales.py#L99-L102) trims whitespace and separates blank scores from failed conversions. The [1–10 range check](../src/rating_rules.py#L3-L5) comes later.

```python
rating_text = sales["rating"].str.strip()
blank_rating = rating_text == ""
sales["rating_value"] = pd.to_numeric(rating_text, errors="coerce")
sales["rating_parse_error"] = (~blank_rating) & sales["rating_value"].isna()
```

### 4.5 Monetary conversion using Decimal

The cleaner [applies this function to tax and total](../src/Clean_sales.py#L105-L111). Reading the text directly into `Decimal` preserves the source precision for the tax calculation.

```python
def parse_money(text):
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None
```

### 4.6 Conversion errors and missing values

For invoice [`749-81-8133` on line 19](../data/raw/cash_sales.csv?plain=1#L19), the blank rating becomes `NaN` with `rating_parse_error = False`. Unreadable, nonblank text would set that flag to `True`.

For totals, the [recovery check](../src/Clean_sales.py#L121-L124) requires an empty field after trimming and a positive tax amount. This prevents an unreadable entry from being silently replaced.

### 4.7 Before and after

Cash invoice [`849-09-3807` on line 184](../data/raw/cash_sales.csv?plain=1#L184) still has a missing total at the end of this phase.

| Source field | Original text | Converted field | Value before recovery |
|---|---|---|---|
| Date | `2/18/2019` | `sale_date` | `2019-02-18` |
| Rating | `6.6` | `rating_value` | `6.6` (numeric) |
| Tax 5% | `30.919` | `tax_5_percent_value` | `Decimal('30.919')` |
| Total | Blank | `total_value` | `None` |

### 4.8 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** All 1,000 dates parsed successfully. Eight ratings and 21 totals were blank. No nonblank rating, tax, or total failed conversion.
>
> **979 invoices** had both tax and total amounts available for comparison, including 323 cash purchases and 656 electronic payments.

## Phase 5 — Missing-total recovery

### 5.1 Objective

Fill blank invoice totals when the recorded tax supports the calculation. Keep a flag on each recovered invoice so readers can distinguish calculated amounts from totals supplied in the CSV.

### 5.2 The missing-total problem

After duplicate removal, 21 cash invoices have a tax amount but no total. Adding only the recorded totals would leave those purchases out of sales figures.

### 5.3 Why multiply the tax by 21?

A 5% tax is one twentieth of the price before tax. That makes the pre-tax price 20 times the tax. Adding the tax itself brings the invoice total to **21 times the tax**.

For invoice [`849-09-3807`](../data/raw/cash_sales.csv?plain=1#L184), the recorded tax is `30.919`.

| Calculation | Amount |
|---|---:|
| Price before tax (`30.919 × 20`) | 618.380 |
| Total including tax (`618.380 + 30.919`) | 649.299 |

### 5.4 Verifying the formula across both files

The cleaner [selects rows with both amounts available](../src/Clean_sales.py#L113-L119) and [compares each total with the tax multiplied by 21](../src/Clean_sales.py#L50-L52). It adds up the comparisons and mismatches across both files before [deciding whether to allow recovery](../src/Clean_sales.py#L129-L134).

```python
tax_rule_verified = rows_checked > 0 and total_mismatches == 0
```

**One mismatch in either file disables recovery for both.** Recovery also stays off if there are no complete pairs to check.

### 5.5 Identifying eligible invoices

While checking each file, the cleaner [saves the row indices](../src/Clean_sales.py#L121-L124) of invoices with a blank original total and a positive, successfully parsed tax amount.

```python
blank_total = sales["total"].str.strip().eq("")
valid_tax = sales["tax_5_percent_value"].gt(0)
candidates = sales.loc[blank_total & valid_tax]
```

Checking the original text matters. Phase 4 converts both a blank and an unreadable total to `None`. Only the blank qualifies for recovery.

### 5.6 Recovering the totals

The cleaner passes each file's candidate indices and the shared verification result to [`recover_missing_totals()`](../src/money_rules.py#L1-L6).

```python
def recover_missing_totals(batch, candidate_rows, tax_rule_verified):
    batch["total_recovered"] = False
    if tax_rule_verified:
        tax = batch.loc[candidate_rows, "tax_5_percent_value"]
        batch.loc[candidate_rows, "total_value"] = tax * 21
        batch.loc[candidate_rows, "total_recovered"] = True
```

### 5.7 Before and after

For cash invoice `849-09-3807`, the function calculates `30.919 × 21 = 649.299`.

| Field | Before recovery | After recovery |
|---|---|---|
| Original `total` | Blank | Blank |
| `tax_5_percent_value` | `30.919` | `30.919` |
| `total_value` | `None` | `649.299` |
| `total_recovered` | Flag initialized to `False` | `True` |

### 5.8 Safeguards and traceability

Recovered invoices still go through the [same validation checks](../src/Clean_sales.py#L135-L149) as every other invoice. For accepted rows, the [CSV export](../src/Clean_sales.py#L202-L207) includes the recovery flag, source file, and source row. A reviewer can trace this calculated amount back to line 184 of `cash_sales.csv` and inspect the original blank.

### 5.9 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** All 979 complete invoices matched the formula, including 323 cash and 656 electronic payments. The cleaner recovered **all 21 blank totals**, each in the cash file. A separate sum of those 21 recovered amounts gives **7,995.6030** in sales including tax.
>
> The [recovery unit test](../tests/test_money_rules.py#L7-L19) supplies a tax of `5` with verification enabled and checks for a total of `105` and a true recovery flag.

## Phase 6 — Data validation

### 6.1 Objective

Check each invoice against ten rules and record the result of each check. These flags let the cleaner explain why a row failed, even when several fields are wrong.

### 6.2 Why missing values need different rules

A blank rating leaves the sale amount intact. A missing total that Phase 5 could not recover leaves the sale amount unknown. The first invoice can still contribute to sales. The second fails validation.

### 6.3 The ten checks

The cleaner sets [the date flag during conversion](../src/Clean_sales.py#L93-L95) and [the other nine flags after recovery](../src/Clean_sales.py#L132-L149).

| Flag | What passes |
|---|---|
| `invoice_id_valid` | Three digits, a hyphen, two digits, a hyphen, and four digits |
| `date_valid` | A date that parses in month/day/year order |
| `total_valid` | A present total greater than zero |
| `tax_total_valid` | Both amounts are present and the total equals exactly 21 times the tax |
| `rating_valid` | A blank rating or a numeric score from 1 through 10 |
| `branch_valid` | `A`, `B`, or `C` |
| `customer_type_valid` | `Regular` or `VIP` |
| `gender_valid` | `Female` or `Male` |
| `payment_valid` | `Cash`, `Credit card`, or `Ewallet` |
| `product_line_valid` | One of the [six product lines](../src/Clean_sales.py#L60-L63) |

### 6.4 Invoice IDs and dates

The [ID check](../src/Clean_sales.py#L36-L39) matches the entire string. The [date parser](../src/Clean_sales.py#L44-L45) checks whether the date exists. For [cash invoice `849-09-3807`](../data/raw/cash_sales.csv?plain=1#L184), the ID matches the pattern and `2/18/2019` parses as `2019-02-18`. Phase 7 checks whether another row uses that ID.

### 6.5 Financial validation

[Two checks](../src/Clean_sales.py#L47-L52) apply to every invoice, including recovered ones. The recovered total of `649.299` passes both because it is positive and equals `30.919 × 21`. A positive total that disagrees with the tax fails the second check.

### 6.6 Missing and invalid ratings

The [rating rule](../src/rating_rules.py#L3-L5) uses the conversion error flag from Phase 4 to distinguish an omitted score from unreadable text.

```python
def valid_rating(values, parse_errors):
    in_range = values.between(1, 10)
    return (~parse_errors) & (values.isna() | in_range)
```

Invoice [`749-81-8133`](../data/raw/cash_sales.csv?plain=1#L19) has a blank rating. Its sale of `397.614` counts toward sales, and it contributes no score to the average. The [rating tests](../tests/test_rating_rules.py#L5-L26) show that a blank passes and a score of `11` fails.

### 6.7 Categorical validation

The cleaner [checks membership](../src/Clean_sales.py#L41-L42) in the [allowed labels](../src/Clean_sales.py#L55-L64) for five fields. Payment standardization happens first, so the electronic file's `CC` is checked as `Credit card`.

### 6.8 From flags to acceptance

The cleaner waits until it has combined both files, removed additional copies, and set conflicting invoices aside. It then [requires all ten flags to pass](../src/Clean_sales.py#L173-L181) on each remaining row.

```python
passes_all = remaining_sales[rule_columns].all(axis=1)
accepted = remaining_sales.loc[passes_all].copy()
rejected = remaining_sales.loc[~passes_all].copy()
```

For each rejected row, the cleaner [lists every failed check](../src/Clean_sales.py#L183-L193) in the `reason` column.

### 6.9 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** All 344 cash and 656 electronic invoices passed all ten checks. Of these 1,000 invoices, **992 had recorded ratings** and eight had blank ratings.

## Phase 7 — Combining files and flagging invoice conflicts

### 7.1 Objective

Bring cash and electronic payments into one table. Keep one copy of each identical record and preserve competing versions of an invoice for review.

### 7.2 Combining the files

The two files share the same columns. [`pd.concat()`](../src/Clean_sales.py#L151-L153) stacks their rows and assigns a new index. The original `source_file` and `source_row` columns still identify each record.

```python
batches = [batch for _, batch, _ in prepared_files]
all_sales = pd.concat(batches, ignore_index=True)
```

### 7.3 Checking for copies across files

Phase 3 compared rows within each file. The [second duplicate check](../src/Clean_sales.py#L155-L161) can catch a sale that appears in both files.

```python
cross_file_copies = all_sales.duplicated(subset=invoice_fields, keep="first")
```

The comparison uses the ten business fields, including the standardized payment label and the original tax and total text. It excludes the source location, calculated amounts, and validation flags. The first matching row stays in the table.

### 7.4 When the same ID has different details

After exact copies are removed, the [conflict check](../src/invoice_rules.py#L1-L4) flags **every occurrence** of a repeated, correctly formatted ID. This prevents file order from deciding which version of a sale to keep.

```python
def find_invoice_conflicts(sales):
    repeated = sales["invoice_id"].duplicated(keep=False)
    conflicts = repeated & sales["invoice_id_valid"]
    return repeated, conflicts
```

| Case | How the cleaner handles it |
|---|---|
| All ten business fields match | Keep the first row and count the rest as copies. |
| A valid ID repeats with different details | Send all versions to conflict review. |
| A malformed ID repeats with different details | Leave the rows for validation, where the ID check fails. |

In the [conflict unit test](../tests/test_invoice_rules.py#L5-L15), invoice `123-45-6789` appears under branches A and B. Both versions are flagged. This example comes from the test fixture.

### 7.5 Where each row goes

The cleaner [separates conflicts first](../src/Clean_sales.py#L163-L170), then applies the ten validation flags to the remaining rows. All three exports go under `data/clean/`.

| File | Contents |
|---|---|
| `review_conflicts.csv` | Competing versions with source locations and a conflict reason |
| `rejected_rows.csv` | Rows that failed validation, with the failed checks listed |
| `accepted_sales.csv` | Validated invoices, written after the row count balances in Phase 8 |

### 7.6 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** Combining the files produced **1,000 rows**. The cleaner found no additional copies, repeated IDs, or rejected rows. Both review files contained only their headers. Invoice `849-09-3807` appeared once, linked to line 184 of the cash file.

## Phase 8 — Row reconciliation

### 8.1 Objective

Account for every input row before writing the file that SQLite will load. The cleaner counts removed copies alongside accepted, rejected, and conflicting rows.

### 8.2 Balancing the counts

The [reconciliation check](../src/Clean_sales.py#L195-L200) adds the copies removed in Phases 3 and 7. It then compares all four outcomes with the number of data rows read from the two CSVs.

```python
duplicate_copies = within_file_copies + cross_file_copies.sum()
accounted = len(accepted) + duplicate_copies + len(rejected) + len(conflicts)
print(f"Raw rows: {raw_rows} | Accounted for: {accounted}")

if accounted != raw_rows:
    raise ValueError(f"Row count mismatch: input {raw_rows}, accounted for {accounted}")
```

| Outcome | Rows | How they were counted |
|---|---:|---|
| Accepted | 1,000 | Passed all ten checks after conflict handling |
| Duplicate copies | 2 | One from each file, zero additional copies after combining |
| Rejected | 0 | Failed one or more validation checks |
| Conflicts | 0 | Set aside for review because a valid invoice ID repeated |
| **Accounted for** | **1,002** | **345 cash rows + 657 electronic rows** |

The 21 recovered totals are already part of the accepted count. Recovery fills a field on an existing invoice.

### 8.3 What happens if the counts differ?

A mismatch raises `ValueError` before the cleaner [writes the accepted export](../src/Clean_sales.py#L202-L207). Because [`main.py` runs the cleaner with `check=True`](../main.py#L17-L29), a failed cleaning process stops that run before the SQLite load. The conflict and rejection files are written earlier in the cleaning process.

### 8.4 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** The cleaner printed `Raw rows: 1002 | Accounted for: 1002` and wrote 1,000 records to `data/clean/accepted_sales.csv`.
>
> This check balances row counts. It cannot detect an incorrect amount or a missing row offset by an extra row.

## Phase 9 — Loading invoices into SQLite

### 9.1 Objective

Replace the previous set of sales with the current accepted invoices. Each row in the `sales` table represents one invoice and retains its original file and line number.

### 9.2 Preparing the accepted rows

The [loader](../src/load_sales.py#L14-L36) reads `data/clean/accepted_sales.csv` and prepares all rows before opening `data/clean/retail_sales.db`. It maps `branch` to `branch_code`, converts blank ratings to Python `None` (SQL `NULL`), and stores the recovery flag as `1` or `0`.

### 9.3 Storing money as integers

One stored unit represents **0.0001** of a currency unit. This lets SQLite sum whole numbers while preserving four decimal places. [`to_money_units()`](../src/load_sales.py#L8-L12) raises an error if scaling would leave a fractional unit.

```python
def to_money_units(amount):
    scaled = amount * 10_000
    if scaled != scaled.to_integral_value():
        raise ValueError(f"Amount exceeds four decimal places: {amount}")
    return int(scaled)
```

For invoice `849-09-3807`, the [source tax](../data/raw/cash_sales.csv?plain=1#L184) and the recovered total become the following database values.

| Accepted CSV field | CSV value | SQLite column | Stored value |
|---|---:|---|---:|
| `tax_5_percent_value` | 30.919 | `tax_units` | 309190 |
| `total_value` | 649.299 | `total_units` | 6492990 |
| `total_recovered` | `True` | `total_recovered` | 1 |
| `source_row` | 184 | `source_row` | 184 |

### 9.4 Database constraints

The loader [enables foreign keys and runs the schema](../src/load_sales.py#L38-L46). The [schema](../sql/schema.sql#L1-L23) creates the tables if needed and inserts any missing branch codes from A, B, and C.

- `branches.branch_code` identifies a branch. Each sale must reference an existing branch.
- `sales.invoice_id` is the primary key, so a second row with the same ID cannot be inserted.
- The `STRICT` sales table checks positive tax, the tax-to-total relationship, the rating range when present, the recovery flag, and the source line number.

### 9.5 Replacing sales in one transaction

The loader [deletes existing sales and inserts the prepared rows](../src/load_sales.py#L48-L52) in one transaction using a [parameterized insert](../sql/insert_sale.sql).

```python
with connection:
    connection.execute("DELETE FROM sales")
    connection.executemany(insert_sql, sale_rows)
```

If an insert raises an error, SQLite rolls back the replacement and preserves the previous sales. A successful load replaces the **entire** sales table. An invoice missing from a later input also disappears from the table after that load.

### 9.6 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** The [load summary](../src/load_sales.py#L54-L57) reported **1,000 invoices** totaling **322,966.7490** including tax. A separate check of the database found 21 recovery flags set to `1` and 992 recorded ratings.
>
> The [rerun test](../tests/test_safe_rerun.py#L11-L32) loads one sample invoice twice into a temporary database. After each run it checks that the table contains one row totaling 1,050,000 stored units.

## Phase 10 — SQL reporting

### 10.1 Objective

Use the accepted invoices to answer seven retail questions. [`main.py`](../main.py#L31-L73) prints six summaries to the terminal and saves the seventh report as a CSV for invoice-level review.

### 10.2 What each query measures

| Query | Calculation | Example from the supplied files |
|---|---|---|
| [Sales by branch](../sql/sales_by_branch.sql) | Sum tax-inclusive sales by branch | C led with 110,568.7065 |
| [Monthly sales](../sql/monthly_sales.sql) | Group by the first seven characters of `sale_date` | January 2019 led with 116,291.8680 |
| [Product-line sales and ratings](../sql/product_line_sales.sql) | Sum sales, average recorded ratings, and count scores | Food and beverages sold 56,144.8440 with a 7.12 average across 173 ratings |
| [Payment share](../sql/payment_share_by_branch.sql) | Divide cash and electronic invoice counts by each branch's invoice count | 67.65% of A's 340 invoices were electronic |
| [Leading product line by branch](../sql/top_product_line_by_branch.sql) | Rank lines by sales within each branch, breaking ties alphabetically | Home and lifestyle led A with 22,417.1955 |
| [Average invoice by customer type](../sql/average_invoice_by_customer_type.sql) | Average tax-inclusive invoice values for each customer type | VIP averaged 327.79 and Regular averaged 318.12 |
| [Low-rated invoices](../sql/low_rated_invoices.sql) | Select recorded scores below 5 | 150 invoices qualified |

### 10.3 Following one invoice into branch sales

The [branch query](../sql/sales_by_branch.sql) groups the invoices by branch and adds their stored units.

```sql
SELECT branch_code, SUM(total_units) AS sales_units
FROM sales
GROUP BY branch_code
ORDER BY sales_units DESC, branch_code;
```

Invoice `849-09-3807` contributes `6492990` units once to Branch A. [Python divides the sum by 10,000](../main.py#L34-L38) for display. Reading the branch totals alongside the payment report's invoice counts answers the question from the [project overview](../README.md).

| Branch | Invoices | Sales including tax |
|---|---:|---:|
| C | 328 | 110,568.7065 |
| A | 340 | 106,200.3705 |
| B | 332 | 106,197.6720 |

**Branch A recorded the most purchases.** Branch C sold 4,368.3360 more than A despite recording 12 fewer invoices.

### 10.4 How missing ratings affect the reports

The [product-line query](../sql/product_line_sales.sql#L1-L7) includes every accepted sale in `SUM(total_units)`. Both `AVG(rating)` and `COUNT(rating)` skip `NULL` scores. For example, invoice `749-81-8133` contributes `397.6140` to Fashion accessories sales while leaving its rating average and count unchanged.

The [low-rating query](../sql/low_rated_invoices.sql#L1-L4) also skips missing scores. It orders qualifying invoices by rating and then invoice ID. [pandas writes the results](../main.py#L69-L73) to `data/clean/low_rated_invoices.csv` with the ID, date, branch, product line, and rating.

### 10.5 Validation checkpoint

> [!NOTE]
> **Observed with the supplied files.** The six terminal summaries and the 150-row CSV were produced. Adding the three displayed branch totals separately gives **322,966.7490**, matching the SQLite load summary. This comparison checks agreement between two outputs from the same database.
