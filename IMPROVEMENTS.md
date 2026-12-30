# The Problem

Which retail branch generated the highest sales during the first quarter of 2019?

For a store manager comparing three retail branches, the answer depends on whether every payment channel is represented in the analysis. A [comparison of the project's validated invoices](README.md#why-input-completeness-matters) revealed that Branch A generated the highest tax-inclusive sales among 656 electronic transactions recorded between January 1 and March 30, 2019. However, including the remaining 344 cash transactions placed Branch C first.

Although both calculations were correct for their respective datasets, they produced different business conclusions. This example illustrates the importance of data completeness, a fundamental dimension of data quality that concerns whether all expected records are present within a dataset [1].

The existing Retail Sales Pipeline addresses these reporting requirements through a local Extract, Transform and Load (ETL) process. Using Python and pandas, the [data cleaning script](src/Clean_sales.py) processes two CSV files, standardizes payment methods, removes duplicate records, recovers missing invoice totals and validates individual transactions. Accepted invoices are subsequently [loaded into SQLite](src/load_sales.py), where seven [SQL queries](sql/) generate business reports.

Several safeguards are already implemented. The [row reconciliation process](src/Clean_sales.py#L195-L200) accounts for received records, while database constraints enforce data integrity. The loader also uses a transaction to preserve existing sales records if an insertion fails, consistent with the transaction management behavior documented by the Python Software Foundation [2].

However, successful reconciliation cannot independently establish whether every expected transaction was supplied. Since each successful database load replaces the existing sales records, a readable but incomplete dataset could replace previously complete information without violating the current reconciliation rules.

Further limitations exist throughout the pipeline. Financial recovery depends on a shared tax relationship across both input files, reporting accuracy is not automatically reconciled against validated sales, and the [current execution process](main.py) provides limited support for recovering individual processing stages. Additionally, the [automated test suite](tests/) covers selected business rules and repeated database loading, leaving several failure scenarios untested.

As transaction volumes and reporting requirements increase, these limitations could make inconsistencies more difficult to identify, investigate and resolve. The central engineering challenge is therefore to maintain confidence in the completeness, accuracy and reproducibility of retail sales information throughout the entire data processing lifecycle.

# The Goal

The goal of this proposal is to improve the reliability, accuracy and reproducibility of the Retail Sales Pipeline while preserving its existing Python, pandas and SQLite architecture.

For a store manager comparing branch performance, reliable reporting requires confidence that the relevant transactions have been received, processed consistently and accurately represented in the final reports. Each reported sales figure should remain traceable to its underlying transactions, and any uncertainty concerning data completeness should be clearly communicated [1].

Research by Schelter et al. [3] describes an approach to automated data quality verification in which quality requirements are expressed as constraints and evaluated using measurable properties of a dataset. Applying this principle to the existing pipeline could provide a systematic foundation for evaluating data quality throughout the processing lifecycle.

We therefore propose investigating how input completeness could be assessed before database replacement, how financial validation and missing-value recovery could be strengthened, and how SQL reporting results could be independently reconciled against validated transactions. Particular attention would also be given to preserving previously validated information, recovering from processing failures and improving the traceability of pipeline executions.

These objectives would be supported by expanded automated testing and reproducible execution environments. Their effectiveness could eventually be evaluated through measurable criteria, including discrepancies between expected and received transaction counts, financial reconciliation differences, consistency across repeated executions and recovery behavior following controlled failures.

As no formal performance baseline has been established, future evaluation would begin by measuring the existing implementation under controlled conditions. Execution time, memory consumption and processing behavior across different dataset sizes could then be compared with those of any subsequently implemented improvements.

The proposed investigation begins with data completeness, since the reliability of every subsequent transformation, database operation and business report depends on the information received from the original sources.

# Section 1 — Data Completeness and Safe Database Loading

## 1.1 Limitations

The existing pipeline assumes that both input files collectively represent all sales transactions within the intended reporting period. Although the [data ingestion process](src/Clean_sales.py#L11-L27) requires both files to be available, their successful ingestion cannot establish whether every expected transaction has been supplied.

The current [row reconciliation mechanism](src/Clean_sales.py#L195-L207) verifies that the number of received records equals the combined number of accepted invoices, duplicate copies, rejected records and invoice conflicts. For the supplied dataset, all 1,002 incoming records were accounted for, resulting in 1,000 accepted invoices and two duplicate copies.

While this mechanism establishes consistency between received and processed records, it relies entirely on information contained within the incoming files. Consequently, transactions omitted before ingestion would remain outside the reconciliation process.

This limitation reflects a broader data quality problem concerning the completeness of information [1]. Fan [4] distinguishes between missing attribute values within existing records and the absence of entire records from a database. This distinction is particularly relevant to the Retail Sales Pipeline. A missing invoice total may be recoverable when sufficient financial information remains available, whereas an entirely absent invoice provides no corresponding record from which its existence or monetary value can be determined.

The potential business impact can be illustrated using the project's [branch sales results](README.md#branch-performance). Branch A recorded total sales of 106,200.3705, exceeding Branch B by only 2.6985. Consider a hypothetical scenario in which [invoice 565-17-3836](data/raw/cash_sales.csv?plain=1#L3), representing a Branch A transaction worth 200.2140, was omitted from the source file. Assuming all other transactions remained unchanged, Branch A's reported sales would decrease to 106,000.1565, placing Branch B ahead by 197.5155 and reversing their second- and third-place rankings.

The implications extend to the database loading process. The [SQLite loader](src/load_sales.py#L31-L57) replaces all existing sales records within a single transaction. Although transactional rollback protects the previous records when an insertion fails [2], an incomplete dataset containing otherwise valid transactions could still be committed successfully. Furthermore, the loader currently performs no explicit check to prevent an unexpectedly empty accepted dataset from replacing existing sales records.

These limitations raise an important engineering question. How could the pipeline establish sufficient confidence in the completeness of incoming transactions before authorizing the replacement of previously validated sales data?

## 1.2 Possible Solutions

Assessing data completeness requires establishing what information is expected before determining whether the received dataset satisfies those expectations [1]. In the context of the Retail Sales Pipeline, this could involve examining the structure of incoming files, evaluating historical transaction patterns or comparing received transactions against independently supplied financial information.

Schelter et al. [3] describe how data quality constraints and historical observations can support automated validation and anomaly detection. In retail environments, Oracle's Sales Audit documentation [5] also describes the reconciliation of calculated transaction totals against figures supplied by point-of-sale systems.

Based on these principles, Table 1 compares three methods that could be adapted to the existing pipeline using Python, pandas and SQLite.

### Table 1. Comparison of Data Completeness Validation Methods

| Method | Advantages | Limitations |
|---|---|---|
| **A. Rule-Based Input Validation** | Could detect missing columns, unexpected file structures, invalid reporting periods and unexpectedly empty datasets using predefined validation rules. Requires relatively limited changes to the existing pipeline. | Requires maintenance when input requirements change. Structurally valid files may still contain incomplete transaction data. |
| **B. Historical Data Comparison** | Could identify unusual changes in transaction volumes, sales amounts and payment distributions by comparing incoming datasets with previous reporting periods [3]. | Requires sufficient historical observations. Seasonal demand, promotional activities and legitimate business changes could generate false alerts. |
| **C. Source Control Total Reconciliation** | Could identify discrepancies by comparing transaction counts and financial totals against independently supplied source figures. Provides a direct basis for investigating differences between expected and processed transactions [5]. | Depends on the availability, accuracy and independence of source figures. Matching aggregate totals may still conceal individual transaction discrepancies. |

As shown in Table 1, each method addresses a different aspect of data completeness. Rule-based validation evaluates predefined expectations, historical comparison identifies deviations from previous observations, and source control total reconciliation evaluates agreement with independently established figures.

The suitability of these methods therefore depends on the information available to the pipeline and the level of assurance required before replacing existing sales records.

## 1.3 Proposed Approach

We propose combining **Rule-Based Input Validation (Method A)** with **Source Control Total Reconciliation (Method C)** whenever independent source figures are available.

The theoretical basis for this approach follows the concept of relative information completeness discussed by Fan [4], in which the completeness of available information can be assessed in relation to additional knowledge about the expected data. Within the proposed pipeline, this knowledge could consist of predefined input requirements, reporting periods and independently supplied transaction summaries.

The first stage would introduce additional validation checks within the existing [data cleaning process](src/Clean_sales.py). Both payment files would be examined for their expected columns, reporting periods and transaction availability. The pipeline would also verify that the accepted dataset contains records before authorizing database replacement. Any violation of mandatory input requirements would prevent the loading process from proceeding.

The second stage would compare processed transactions against independently supplied control totals, following the reconciliation principles described in Oracle Retail Sales Audit [5]. These figures could include expected invoice counts and tax-inclusive sales amounts for each branch and payment channel within the same reporting period.

For example, the current practice dataset contains [345 cash records and 657 electronic payment records](README.md#raw-data-overview). After duplicate removal, these correspond to 344 and 656 unique invoices, respectively. If independently supplied transaction summaries were available, they could provide a reference against which the processed invoice counts and monetary totals could be evaluated. Rejected invoices and conflicting records would need to be accounted for separately when investigating discrepancies.

The final validation decision would occur within the [SQLite loading process](src/load_sales.py#L31-L57), before the existing sales records are deleted. An unexpectedly empty accepted dataset, a failed mandatory validation check or an unresolved discrepancy against required control totals would prevent database replacement and preserve the previous sales records. The existing transaction mechanism would continue to provide rollback protection against database insertion failures [2].

When independent control totals are unavailable, the pipeline could still perform rule-based validation. However, transaction completeness would remain unverified, and database replacement could require explicit review before proceeding. This distinction would prevent successful structural validation from being interpreted as confirmation that every expected transaction had been received.

Historical data comparison could be introduced as a supplementary monitoring mechanism once sufficient observations from comparable reporting periods become available. The current practice dataset covers January through March 2019, providing limited evidence from which to establish reliable expectations for recurring seasonal patterns or long-term transaction volumes.

The proposed approach would preserve the existing Python, pandas and SQLite architecture without requiring additional software dependencies. Its principal trade-offs would involve maintaining validation rules, obtaining reliable source information and managing exceptions when discrepancies occur.

If implemented, its effectiveness could be evaluated using controlled datasets containing deliberately omitted transactions, unexpected empty batches, mismatched reporting periods and legitimate changes in transaction volume. Evaluation would examine the proportion of incomplete datasets correctly identified, the frequency of valid datasets incorrectly rejected and the preservation of previously validated sales records following unsuccessful validation.

Establishing confidence in the completeness of incoming transactions would provide the foundation for examining the accuracy of their individual financial values, particularly when invoice totals are missing or inconsistent with their recorded tax amounts.

---
# References
[1] Government Data Quality Hub, “The Government Data Quality Framework,” GOV.UK, Dec. 3, 2020. Accessed Dec. 30, 2026.

[2] Python Software Foundation, “sqlite3 — DB-API 2.0 interface for SQLite databases,” Python 3.14 Documentation, sec. “How to use the connection context manager.” Accessed Dec. 30, 2026.

[3] S. Schelter, D. Lange, P. Schmidt, M. Celikel, F. Biessmann, and A. Grafberger, “Automating Large-Scale Data Quality Verification,” Proceedings of the VLDB Endowment, vol. 11, no. 12, pp. 1781–1794, 2018, doi: 10.14778/3229863.3229867.

[4] W. Fan, “Data Quality: Theory and Practice,” in Web-Age Information Management, Lecture Notes in Computer Science, vol. 7418, Springer, 2012, pp. 1–16, doi: 10.1007/978-3-642-32281-5_1.

[5] Oracle Corporation, “Sales Audit Overview,” Oracle Retail Merchandising Foundation Cloud Service, Oracle Retail Sales Audit Documentation. Accessed Dec. 30, 2026.
