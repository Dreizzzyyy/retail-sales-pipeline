# Retail sales pipeline walkthrough

[Project overview](../README.md) · [Run the pipeline](../README.md#run-the-pipeline) · [Architecture decisions](architecture.md)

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
