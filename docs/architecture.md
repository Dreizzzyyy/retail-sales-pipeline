# Architecture decisions

## What one row represents

Each row in `sales` represents one accepted invoice. The invoice ID is the
primary key. A customer can make several purchases, so `COUNT(*)` measures
purchases. Each invoice keeps its source filename and the line where its
CSV record began, with the header counted as line 1. These fields let a
reviewer trace a reported amount to the raw input.

## Combining files and handling repeated IDs

The inputs have the same business columns and contain different purchases.
The cleaner trims payment labels and applies file-specific aliases before
comparing rows. In the cash file, `Paid` becomes `Cash`. In the electronic
file, `CC` becomes `Credit card`. It removes exact copies within each file,
stacks the rows with `pandas.concat`, and checks again for copies across
files. The comparison uses the ten business fields and excludes provenance
because two copies occupy different source lines.

After exact copies are removed, two rows with the same valid invoice ID
and different details leave competing versions of a sale. Both go to
`data/clean/review_conflicts.csv` with their sources and a reason.
Choosing the first version would make the result depend on input order.
Other rows that fail validation go to `data/clean/rejected_rows.csv`,
which lists the failed checks. The cleaner writes the accepted export
only after reconciling the input count to accepted rows, duplicate copies,
rejected rows, and conflict rows.

## Monetary amounts

The cleaner parses tax and total as decimal numbers. The sales table stores
them as integers in ten-thousandths of a currency unit. For example,
`708.3195` is stored as `7083195`. Integer sums preserve the precision of
the source amounts. Reports divide stored units by 10,000 for display.
The loader raises an error if an amount cannot be represented at this scale.

## Recovering missing totals

At a 5% tax rate, the pre-tax sale is 20 times the tax. Adding the tax gives
a tax-inclusive total of 21 times the tax. A different tax rate or rounding
convention could invalidate that calculation, so the cleaner verifies it
on both files before filling any blanks. At least one row must have both
amounts present, and every comparable pair must match exactly. The tolerance
is zero because these source decimals support an exact comparison.

On the practice files, all 979 comparable invoices matched after the two
duplicate copies were removed. Of the 22 cash rows with a blank total,
21 unique invoices qualified for recovery. A row needs a genuinely blank
total and a finite, positive tax. A nonblank, unreadable total fails
validation. If the relationship fails verification, all blanks stay
unfilled and those rows fail the positive-total check.

For invoice `130-98-8941` on line 5 of `cash_sales.csv`, tax was `22.491`
and total was blank. The recovered total is `22.491 × 21 = 472.311`.
The loader records `total_recovered = 1` so an analyst can identify
calculated amounts. Recovery retains these sales in branch totals while
keeping their origin visible.

## Missing and invalid ratings

A blank rating means no score was recorded. The invoice still contributes
to sales, and SQLite stores its rating as `NULL`. An average filled in for
that row would give an unobserved opinion weight in the result. During
parsing, the cleaner tracks whether nonblank text failed to convert to a
number. That error, or a score outside the inclusive range 1–10, makes the
rating invalid.

SQL's `AVG(rating)` skips `NULL`. The product-line report puts
`COUNT(rating)` beside each average to show its denominator. Across the
practice files, 992 of 1,000 accepted invoices had observed ratings. A group
with no observed ratings has a count of zero and displays its average as
`N/A`. [Product-line report](../sql/product_line_sales.sql)

## Database relationships

Each sale references one of the three branch codes in `branches`. The
foreign key prevents an unknown branch from being loaded. A lookup table
gives future branch attributes, such as a name, a single place to live.
Customer type, payment, and product line stay on the invoice as validated
labels. This repeats a few short strings and keeps the reports simple.
The full column definitions and constraints are in the [schema](../sql/schema.sql).

```mermaid
erDiagram
    branches ||..o{ sales : records
    branches {
        TEXT branch_code PK
    }
    sales {
        TEXT invoice_id PK
        TEXT branch_code FK
    }
```

## Loading the current snapshot

The two input files represent the full sales period. The loader enables
foreign keys, then replaces the contents of `sales` with all accepted
invoices in one transaction. If an insert fails, SQLite rolls back the
replacement and retains the previous sales snapshot. An invoice removed
from a later full input also drops out of the database on the next
successful load. A feed containing only new sales would need a different
load strategy.

With identical input, rerunning produces the same invoice count and total.
The practice files produce 1,000 invoices totaling 322,966.7490 including
tax. The [safe-rerun test](../tests/test_safe_rerun.py) exercises the real
loader twice against one temporary database and checks both measures after
each run.
