# Retail Sales Pipeline — Engineering Review and Improvements

## Review Objectives

The objective of this engineering review is to evaluate the existing Retail Sales Pipeline, identify its technical limitations and explore potential improvements using established data engineering practices.

The review aims to improve data reliability, processing efficiency, scalability and maintainability while preserving the project's accessibility as an independently developed portfolio project.

The primary goal is to achieve high data quality, accurate business reporting and reliable pipeline execution using free and open-source technologies. Emphasis is placed on preventing data loss, minimizing operational costs, reducing unnecessary complexity and developing practical solutions that can run within the existing local computing environment.

## 1. Data Processing

For a store manager comparing branches, the first test of data quality is whether the sales report includes every payment channel.

### Current Limitations

Each [manual execution](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/main.py#L10-L29) reprocesses both CSV files. Although the [data cleaning process](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/src/Clean_sales.py#L195-L207) accounts for every record received, it cannot independently establish whether all transactions were supplied. An analysis of the January–March 2019 dataset revealed that Branch A led in sales among the 656 electronic invoices, while Branch C led across all 1,000 accepted invoices. Furthermore, an isolated test of the [SQLite loader](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/src/load_sales.py#L31-L57) demonstrated that an accepted CSV containing only its column headers could remove all 1,000 existing invoices from a temporary database without triggering an error.

### Potential Solutions

Addressing these limitations requires evaluating approaches that protect data completeness, improve processing efficiency and accommodate changing business requirements.

| Solution | Application to the project | Advantages | Disadvantages |
|---|---|---|---|
| **Input Completeness Validation** | Verify both payment files and accepted invoice counts before loading. | Protects existing records from unexpected empty loads. | A positive record count alone cannot guarantee completeness. |
| **Scheduled Batch Processing** | Execute the pipeline automatically after business hours using Cron. | Reduces manual intervention and establishes predictable reporting schedules. | Scheduled execution may occur before all files arrive. |
| **Event-Driven Batch Processing** | Use [Apache Airflow](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/asset-scheduling.html#multiple-assets) to initiate processing after both files are updated. | Accommodates irregular delivery schedules. | Updated files may still represent different reporting periods. |
| **Incremental Loading** | Use [SQLite UPSERT](https://www.sqlite.org/lang_upsert.html) to insert new invoices and update corrected transactions. | Reduces unnecessary database writes. | Requires reliable change detection and separate handling of deleted records. |
| **Change Data Capture (CDC)** | Use [Debezium](https://debezium.io/documentation/reference/stable/architecture.html) to capture changes from a transactional database. | Tracks inserts, updates and deletions. | Requires a compatible source database beyond the existing CSV inputs. |
| **Micro-Batch Processing** | Use [Apache Spark](https://spark.apache.org/docs/latest/streaming/index.html) to process small groups of transactions at frequent intervals. | Improves data freshness. | Requires frequent source updates and checkpoint management. |
| **Streaming Processing** | Process checkout transactions continuously using Apache Kafka and Apache Flink. | Supports near-real-time sales monitoring. | Requires continuous event ingestion and mechanisms for handling duplicate and late transactions. |

### Recommended Approach

Prioritize **Input Completeness Validation** using the existing [Python and SQLite environment](https://docs.python.org/3/library/sqlite3.html), without introducing additional licensing or infrastructure costs. Following the reconciliation principles described in [Oracle Retail Sales Audit](https://docs.oracle.com/en/industries/retail/retail-merchandising-foundation-cloud/latest/rsaat/sales-audit-overview.htm), validate both payment sources against the expected reporting period and compare transaction totals with store-provided figures when available. If a required validation check fails or the accepted dataset is unexpectedly empty, stop the loading process and preserve the previous sales records.

---

Establishing these validation safeguards also raises a broader architectural consideration concerning where data quality checks should occur throughout the pipeline. The following section examines how **Medallion Architecture** could organize these responsibilities across raw, validated and reporting-ready data.
