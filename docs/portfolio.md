# Retail sales pipeline portfolio summary

## GitHub listing

**Repository name** `retail-sales-pipeline`

**Description** Python and SQLite pipeline that cleans retail sales CSVs, reconciles invoice counts, and reports tax-inclusive sales across three branches.

**Topics** `python`, `pandas`, `sql`, `sqlite`, `etl`, `data-engineering`, `pytest`, `retail-analytics`

## CV bullet

- Built a Python and SQLite ETL pipeline that reconciled 1,002 raw sales rows into 1,000 unique invoices, recovered 21 missing totals using a verified tax rule, and produced seven SQL reports.

## 30-second interview answer

“I started with two practice sales files, one for cash and one for electronic payments. I cleaned the payment labels and removed duplicate invoices. I checked the tax formula against 979 complete invoices before using it to recover 21 missing totals. I loaded the results into SQLite and tested that rerunning the load kept the same invoice count and sales total. The reports showed that branch A led in purchases and branch C led in sales.”
