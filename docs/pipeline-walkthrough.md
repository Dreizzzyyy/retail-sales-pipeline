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
