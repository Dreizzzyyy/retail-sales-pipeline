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
| **Event-Driven Batch Processing** | Use Apache Airflow <sup>[1](#ref-1)</sup> to initiate processing after both files are updated. | Accommodates irregular delivery schedules. | Updated files may still represent different reporting periods. |
| **Incremental Loading** | Use SQLite UPSERT <sup>[2](#ref-2)</sup> to insert new invoices and update corrected transactions. | Reduces unnecessary database writes. | Requires reliable change detection and separate handling of deleted records. |
| **Change Data Capture (CDC)** | Use Debezium <sup>[3](#ref-3)</sup> to capture changes from a transactional database. | Tracks inserts, updates and deletions. | Requires a compatible source database beyond the existing CSV inputs. |
| **Micro-Batch Processing** | Use Apache Spark <sup>[4](#ref-4)</sup> to process small groups of transactions at frequent intervals. | Improves data freshness. | Requires frequent source updates and checkpoint management. |
| **Streaming Processing** | Process checkout transactions continuously using Apache Kafka and Apache Flink. | Supports near-real-time sales monitoring. | Requires continuous event ingestion and mechanisms for handling duplicate and late transactions. |

### Recommended Approach

Prioritize **Input Completeness Validation** using the existing Python and SQLite environment <sup>[5](#ref-5)</sup>, without introducing additional licensing or infrastructure costs. Following the reconciliation principles described in Oracle Retail Sales Audit <sup>[6](#ref-6)</sup>, validate both payment sources against the expected reporting period and compare transaction totals with store-provided figures when available. If a required validation check fails or the accepted dataset is unexpectedly empty, stop the loading process and preserve the previous sales records.

---

Establishing these validation safeguards also raises a broader architectural consideration concerning where data quality checks should occur throughout the pipeline. The following section examines how **Medallion Architecture** could organize these responsibilities across raw, validated and reporting-ready data.

## 2. Medallion Architecture

Ensuring that all expected transactions are received is the first step toward reliable reporting. Maintaining data quality throughout subsequent transformations and reporting processes is equally important. The Medallion Architecture provides a framework for organizing these responsibilities into Bronze, Silver and Gold layers, with data quality progressively improving at each stage <sup>[7](#ref-7)</sup>.

### Current Limitations

The current pipeline uses Medallion Architecture as a [conceptual representation](https://github.com/Dreizzzyyy/retail-sales-pipeline#how-the-pipeline-maps-to-the-medallion-pattern) of its processing stages, without implementing three dedicated storage layers. Although the [cleaning process](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/src/Clean_sales.py#L195-L207) enforces row reconciliation, the [SQLite loader](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/src/load_sales.py#L50-L57) reports invoice counts and financial totals after committing the transaction. Additionally, the [reporting process](https://github.com/Dreizzzyyy/retail-sales-pipeline/blob/main/main.py#L31-L51) generates individual reports without automatically verifying their aggregate totals against validated sales records. Consequently, future changes to reporting queries could introduce discrepancies that remain undetected despite successful pipeline execution.

#### Reporting Reconciliation Analysis

An independent reconciliation was performed by comparing the aggregate sales from three existing SQL reports against the total stored in SQLite.

| Reporting output | Total sales including tax | Difference |
|---|---:|---:|
| SQLite sales table | 322,966.7490 | — |
| Sales by branch | 322,966.7490 | 0.0000 |
| Monthly sales | 322,966.7490 | 0.0000 |
| Product line sales | 322,966.7490 | 0.0000 |

All three reports reconciled successfully across the 1,000 accepted invoices. However, this comparison was performed during the engineering review and is not currently enforced by the pipeline.

### Potential Solutions

The Medallion Architecture can provide a logical framework for assigning validation responsibilities and defining how the pipeline should respond when data quality checks fail.

| Layer | Proposed validation | Failure handling | Advantages | Disadvantages |
|---|---|---|---|---|
| **Bronze — Raw Data** | Verify source availability, expected columns, reporting periods and source-provided totals. | Suspend processing when required inputs are incomplete. | Identifies source inconsistencies before transformation. | Requires reliable source information and completeness criteria. |
| **Silver — Validated Data** | Reconcile accepted invoices and monetary totals against records inserted into SQLite before committing. | Roll back the loading transaction when discrepancies are detected. | Protects previously validated records and improves loading reliability. | Introduces additional validation queries and may extend transaction duration. |
| **Gold — Reporting Data** | Compare aggregate sales reports against validated SQLite sales totals. | Withhold inconsistent reports and record the discrepancy for investigation. | Detects financial discrepancies before reports reach decision-makers. | Matching totals cannot detect every classification or calculation error. |

#### Supporting Technologies

| Technology | Potential application |
|---|---|
| Python | Coordinate validation checks and handle failures. |
| pandas | Validate incoming datasets and calculate reconciliation metrics. |
| SQLite | Enforce database constraints and execute financial reconciliation queries. |
| Great Expectations | Define and execute reusable data quality expectations. |
| dbt Core | Implement SQL-based transformations and data quality tests with a compatible database adapter. |

### Recommended Approach

Implement **automated reporting reconciliation** using the existing Python and SQLite environment, following the progressive data quality principles described in the Databricks Medallion Architecture documentation <sup>[7](#ref-7)</sup>. Before displaying reports, independently compare the branch, monthly and product-line sales totals against the validated SQLite sales total using integer monetary units, consistent with the financial reconciliation principles described in Oracle Retail Sales Audit <sup>[6](#ref-6)</sup>. Withhold the affected reporting outputs when discrepancies are detected, without introducing additional software licensing or infrastructure costs.

---

Defining validation responsibilities across processing layers establishes a framework for maintaining data quality. The next consideration is how these datasets should be stored, retained and made available for analysis. The following section examines the roles of **staging areas, databases, data warehouses and data lakes** within the retail sales pipeline.

## References

1. <a name="ref-1"></a>Apache Airflow. [Asset-Aware Scheduling — Multiple assets](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/asset-scheduling.html#multiple-assets).
2. <a name="ref-2"></a>SQLite. [UPSERT](https://www.sqlite.org/lang_upsert.html).
3. <a name="ref-3"></a>Debezium. [Debezium Architecture](https://debezium.io/documentation/reference/stable/architecture.html).
4. <a name="ref-4"></a>Apache Spark. [Structured Streaming Programming Guide](https://spark.apache.org/docs/latest/streaming/index.html).
5. <a name="ref-5"></a>Python Software Foundation. [sqlite3 — DB-API 2.0 interface for SQLite databases](https://docs.python.org/3/library/sqlite3.html).
6. <a name="ref-6"></a>Oracle. [Sales Audit Overview](https://docs.oracle.com/en/industries/retail/retail-merchandising-foundation-cloud/latest/rsaat/sales-audit-overview.htm). Oracle Retail Merchandising Foundation Cloud Service.
7. <a name="ref-7"></a>Databricks. [What is the medallion lakehouse architecture?](https://docs.databricks.com/aws/en/lakehouse/medallion).
