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

The final validation decision would occur within the [SQLite loading process](src/load_sales.py#L31-L57), before the existing sales records are deleted. We propose introducing an explicit database replacement authorization policy that would determine whether an incoming dataset satisfies the conditions required for replacing previously validated sales information.

Automatic authorization would require successful completion of all mandatory input and financial validation checks, a nonempty accepted dataset and successful reconciliation against independently supplied control totals. Following the reconciliation principles described in Oracle Retail Sales Audit [5], any unresolved difference between expected and processed financial figures would prevent database replacement until the discrepancy had been investigated and the dataset revalidated.

When independent control totals are unavailable, the pipeline would classify transaction completeness as **unverified** and suspend automatic database replacement. This distinction reflects the principle that data completeness concerns the presence of expected records [1], which structural validation alone cannot establish.

Under these circumstances, a designated reporting owner could authorize an exceptional replacement after reviewing the available source information, validation results and associated business risks. The authorization would require a recorded decision, reviewer identity, timestamp and justification. The dataset would retain its unverified completeness status, and any subsequently published reports would communicate this limitation to users.

Exceptional authorization would apply exclusively to the absence of independent control totals. It would not override failed mandatory validation checks, unexpectedly empty accepted datasets, unresolved financial discrepancies or known differences against available control totals.

The [SQLite loader](src/load_sales.py#L31-L57) would require a valid authorization record associated with the current pipeline execution and accepted dataset. Missing, incomplete or inconsistent authorization information would prevent the replacement operation from proceeding.

Once authorization had been established, the existing database transaction mechanism would continue to provide rollback protection against insertion failures [2]. If authorization were withheld, previously validated sales records and the most recently published reporting outputs would remain unchanged.

Historical data comparison could be introduced as a supplementary monitoring mechanism once sufficient observations from comparable reporting periods become available. The current practice dataset covers January through March 2019, providing limited evidence from which to establish reliable expectations for recurring seasonal patterns or long-term transaction volumes.

The proposed approach would preserve the existing Python, pandas and SQLite architecture without requiring additional software dependencies. Its principal trade-offs would involve maintaining validation rules, obtaining reliable source information and managing exceptions when discrepancies occur.

If implemented, its effectiveness could be evaluated using controlled datasets containing deliberately omitted transactions, unexpected empty batches, mismatched reporting periods and legitimate changes in transaction volume. Evaluation would examine the proportion of incomplete datasets correctly identified, the frequency of valid datasets incorrectly rejected and the preservation of previously validated sales records following unsuccessful validation.

Establishing confidence in the completeness of incoming transactions would provide the foundation for examining the accuracy of their individual financial values, particularly when invoice totals are missing or inconsistent with their recorded tax amounts.

# Section 2 — Financial Data Validation and Recovery

## 2.1 Limitations

An invoice may be present in the source dataset while still containing insufficient or inconsistent financial information. In the Retail Sales Pipeline, this situation occurs when a transaction contains a recorded tax amount but lacks its corresponding invoice total.

The existing [financial recovery process](src/money_rules.py#L1-L6) relies on the relationship between the recorded tax and the tax-inclusive transaction amount. Under the dataset's 5% tax rate, the total invoice value can be calculated by multiplying the recorded tax by 21.

Before applying this calculation, the [data cleaning process](src/Clean_sales.py#L113-L134) verifies the financial relationship across both payment files. As documented in the [pipeline walkthrough](docs/pipeline-walkthrough.md#phase-5--missing-total-recovery), all 979 invoices containing comparable financial values satisfied the expected relationship, allowing the recovery of 21 missing invoice totals representing 7,995.6030 in tax-inclusive sales.

Although this approach provides a conservative safeguard against applying an unsupported financial calculation, its dependence on a shared validation condition introduces a limitation. A single discrepancy between the recorded tax and invoice total in either payment file would disable automatic recovery across both datasets.

For example, if one electronic transaction contained an inconsistent tax amount, the existing validation logic would prevent the recovery of all 21 missing cash transaction totals in the supplied dataset, assuming all other records remained unchanged. These transactions would subsequently fail the [positive-total validation requirement](src/Clean_sales.py#L135-L140) and be excluded from accepted sales. This hypothetical scenario illustrates how an isolated financial inconsistency could affect otherwise unrelated transactions.

A further consideration concerns the distinction between data consistency and data accuracy. Fan [4] identifies these as separate dimensions of data quality. Within the current implementation, recovered totals are calculated using the same mathematical relationship subsequently used to validate them. Consequently, a recovered amount may satisfy the expected financial relationship even when its underlying tax value is incorrect.

The [independent financial verification](README.md#independent-financial-verification) previously conducted against the original dataset confirmed that all 21 recovered amounts matched their corresponding transaction totals. However, this comparison remains separate from the automated pipeline, and its results cannot establish the accuracy of future recoveries under different source conditions.

Another limitation arises from the handling of monetary precision. The cleaner evaluates financial relationships using Python's `Decimal` arithmetic, while the [SQLite loader](src/load_sales.py#L8-L24) requires monetary amounts to be exactly representable in units of 0.0001. Python's decimal documentation distinguishes fixed-point validation from rounding and describes mechanisms for detecting values that exceed a specified decimal scale [6].

For instance, a hypothetical tax amount of 1.00001 and a corresponding invoice total of 21.00021 would satisfy the existing mathematical relationship. However, neither amount could be represented exactly using the database's current monetary scale. Consequently, an otherwise accepted invoice could interrupt the entire loading process during monetary conversion, before the database connection is established.

These limitations raise two related engineering questions. How could the pipeline strengthen the reliability of financial recovery while limiting the impact of isolated inconsistencies? Furthermore, how could monetary validation be applied consistently throughout the cleaning and loading processes while preserving financial precision?

## 2.2 Possible Solutions

Financial data recovery requires determining the conditions under which missing monetary values can be reconstructed reliably. Applying an established mathematical relationship can preserve transactions that would otherwise be excluded from reporting. However, the reliability of the recovered values depends on the accuracy of the underlying financial information and the applicability of the recovery rule [4].

Fan et al. [7] introduced conditional functional dependencies as a means of expressing data integrity constraints that apply to particular subsets of a dataset. This concept provides a theoretical foundation for investigating whether financial validation rules should apply collectively across all transactions or independently within groups governed by specific business conditions.

An alternative approach involves referring uncertain transactions for further investigation. Oracle Retail Sales Audit documentation [5] describes how automated validation can be complemented by an interactive audit process in which identified discrepancies are examined and corrected.

Table 2 compares three financial validation and recovery methods that could be adapted to the existing Retail Sales Pipeline.

### Table 2. Comparison of Financial Validation and Recovery Methods

| Method | Advantages | Limitations |
|---|---|---|
| **A. Batch-Wide Financial Validation** | Applies a consistent financial relationship across the entire dataset. Requires relatively limited changes to the existing recovery logic and provides a conservative safeguard when the relationship cannot be verified. | A single discrepancy could prevent the recovery of otherwise eligible transactions across both payment files. |
| **B. Group-Specific Financial Validation** | Could restrict the impact of financial inconsistencies to affected transaction groups, allowing recovery to continue within independently validated groups [7]. | Requires documented grouping criteria, sufficient supporting observations and reliable knowledge of applicable financial rules. Additional validation logic would increase maintenance requirements. |
| **C. Exception-Based Financial Review** | Allows uncertain transactions to be investigated using original sales records or other independent financial evidence. Supports traceability and reduces reliance on unsupported assumptions [5]. | Requires access to reliable reference information and additional review effort. Unresolved discrepancies could delay reporting. |

As illustrated in Table 2, the methods differ primarily in the scope of financial validation, their dependence on external information and their handling of uncertain transactions.

Regardless of the recovery method selected, financial values would also require consistent precision validation. Python's `Decimal` module provides mechanisms for validating fixed-point values and detecting monetary amounts that cannot be represented at a specified decimal scale without losing information [6].

## 2.3 Proposed Approach

We propose retaining **Batch-Wide Financial Validation (Method A)** while introducing **Exception-Based Financial Review (Method C)** and consistent monetary precision validation across the cleaning and loading stages.

The existing dataset provides a practical justification for retaining the current financial relationship. As documented in the [missing-total recovery process](docs/pipeline-walkthrough.md#phase-5--missing-total-recovery), all 979 comparable invoices satisfied the relationship between the recorded tax and the tax-inclusive transaction amount. Furthermore, an [independent comparison against the original dataset](README.md#independent-financial-verification) confirmed that all 21 recovered invoice totals matched their original values.

These observations support the applicability of the existing recovery rule to the supplied dataset. However, further evidence would be required to establish its suitability for transactions governed by different taxation or rounding policies.

Although group-specific validation could reduce the impact of isolated discrepancies, the current project provides no documented evidence that cash and electronic transactions are subject to different financial rules. Separating validation solely by payment method could therefore introduce unnecessary complexity without establishing a stronger basis for financial recovery.

Under the proposed approach, the [existing recovery function](src/money_rules.py) would continue reconstructing genuinely missing invoice totals when the financial relationship has been successfully verified. Transactions containing inconsistent monetary values, unreadable financial information or insufficient evidence for recovery would be identified for further investigation.

Following the distinction between data consistency and accuracy discussed by Fan [4], financial validation would distinguish between the successful reconstruction of a missing invoice total and the independent confirmation of its accuracy.

The existing [financial recovery function](src/money_rules.py#L1-L6) calculates missing invoice totals using the recorded tax amount. The subsequent [financial validation process](src/Clean_sales.py#L129-L140) evaluates the reconstructed value using the same mathematical relationship. Consequently, an incorrect tax amount could produce a financially inaccurate invoice total that remains mathematically consistent with the recorded tax.

An additional limitation arises when individual financial errors offset one another. Consider [invoice 885-56-0389](data/raw/cash_sales.csv?plain=1#L60) and [invoice 541-89-9860](data/raw/cash_sales.csv?plain=1#L108) from the supplied cash sales dataset. Both transactions occurred in February 2019 at Branch C, involved VIP customers and belonged to the Fashion accessories product line.

Their recorded tax amounts of 2.6175 and 12.0720 produce recovered invoice totals of 54.9675 and 253.5120, respectively. Both amounts agree with their corresponding transactions in the [original supermarket sales dataset](README.md#independent-financial-verification).

Consider a hypothetical scenario in which the first tax amount increased by 1.0000 while the second decreased by 1.0000, with all other transaction attributes remaining unchanged. Applying the existing recovery calculation would produce invoice totals of 75.9675 and 232.5120. Although the individual invoices would contain financial errors of equal magnitude and opposite direction, their combined sales amount would remain 308.4795.

Because both transactions share the relevant reporting categories, these offsetting errors would preserve the financial aggregates produced by the existing [SQL reports](sql/). Aggregate reconciliation could therefore succeed while both individual invoice amounts remained inaccurate.

To address this limitation, we propose extending the existing [invoice recovery indicator](sql/schema.sql#L16) with a separate financial verification status for reconstructed transactions.

A recovered invoice would initially be classified as **Reconstructed** when its missing total had been calculated using the verified financial relationship. Where reliable transaction-level evidence was available, the recovered amount would be compared against the corresponding independently recorded invoice total using the invoice identifier and the existing four-decimal monetary precision.

A matching amount would receive an **Independently Verified** status, while a difference would receive a **Discrepancy Identified** status and require financial investigation. Where independent evidence was unavailable, the invoice would retain its reconstructed status, allowing the remaining uncertainty to be communicated explicitly.

Independent evidence could include original transaction records, sales receipts or separately maintained point-of-sale records. Aggregate financial summaries would remain useful for identifying broader discrepancies, although they could not independently establish the accuracy of every reconstructed transaction.

The proposed verification process would preserve the distinction between financial reconstruction and independent confirmation while maintaining the existing recovery calculation for transactions satisfying the established financial rules.

The proposed review process would extend the existing [rejected-record handling mechanism](src/Clean_sales.py#L183-L193) by recording the affected invoice identifier, original financial values, source filename, source row and reason for investigation. Following the interactive audit principles described in Oracle Retail Sales Audit [5], identified financial discrepancies would remain subject to investigation until sufficient evidence supported their resolution.

The outcome of financial validation would form part of the database replacement authorization policy proposed in Section 1.3. Any unresolved financial discrepancy would prevent replacement of previously validated sales records until the affected transactions had been reviewed and the batch revalidated.

This restriction would also apply when independent source control totals were unavailable. Exceptional authorization for unverified transaction completeness would not permit unresolved financial discrepancies to bypass the financial validation requirements.

The proposed approach would retain the conservative behavior of the existing recovery mechanism. Although a single unresolved discrepancy could still delay processing across both payment files, the authorization policy would prevent partially accepted financial information from automatically replacing previously validated sales records.

To address monetary precision inconsistencies, we propose introducing a shared financial validation rule within [money_rules.py](src/money_rules.py). Both the cleaning and loading processes would verify that tax and invoice amounts can be represented exactly in units of 0.0001, consistent with the existing [SQLite storage design](sql/schema.sql).

Python's `Decimal.quantize()` method, combined with the `Inexact` exception trap, provides a mechanism for detecting values that require rounding to satisfy a specified decimal scale [6]. Applying this validation during cleaning could identify incompatible monetary values before database preparation. The existing loader validation and database constraints would remain additional safeguards against invalid financial records.

The proposed approach would preserve the existing Python, pandas and SQLite architecture without requiring additional software dependencies. Its principal trade-offs would include the administrative effort associated with financial exception review and potential delays when independent verification is unavailable.

If implemented, the effectiveness of these improvements could be evaluated using controlled datasets containing known invoice totals, deliberately omitted values, inconsistent tax amounts and monetary values requiring additional decimal precision. Evaluation would examine recovery accuracy, incorrectly recovered amounts, valid transactions unnecessarily withheld, precision-related validation failures and the preservation of previously validated database records following unresolved discrepancies.

Once the reliability of individual financial transactions has been established, the next consideration is whether their aggregation into business reports accurately represents the underlying sales information.

# Section 3 — Automated Financial Reconciliation and Reporting Accuracy

## 3.1 Limitations

The existing Retail Sales Pipeline generates seven [SQL reports](sql/) from validated transactions stored in SQLite. These reports provide information about branch performance, monthly sales, product-line performance, payment preferences, customer spending and customer satisfaction.

Although the preceding validation stages establish whether individual transactions satisfy the existing business rules, the accuracy of the resulting reports also depends on the correctness of the aggregation, filtering and classification logic applied during reporting.

The [current SQLite loader](src/load_sales.py#L48-L57) calculates the number of loaded invoices and their combined tax-inclusive sales after completing the database transaction. The [reporting process](main.py#L31-L73) subsequently executes each SQL query independently, without automatically comparing the resulting financial aggregates against the database total.

For the supplied dataset, the [documented branch sales results](README.md#branch-performance) reconcile to the same tax-inclusive sales amount of 322,966.7490 recorded during database loading. However, this agreement does not establish that every subsequent reporting execution will produce accurate results.

Furthermore, agreement between aggregate financial totals cannot guarantee the accuracy of their underlying distributions. A hypothetical reporting error that incorrectly assigned a transaction to another branch could alter individual branch performance figures while preserving the overall sales amount.

Similar limitations apply to reports involving filtering conditions. The [low-rated invoice query](sql/low_rated_invoices.sql) currently selects transactions with recorded customer ratings below 5. An examination of the supplied datasets identified 21 distinct invoices with a rating of exactly 5, including [invoice 460-93-5834](data/raw/cash_sales.csv?plain=1#L59).

If the filtering condition were inadvertently changed from `rating < 5` to `rating <= 5`, the number of invoices included in the report would increase from 150 to 171. Such a modification would change the population selected for customer satisfaction analysis without affecting the total sales amount or violating existing database constraints.

Reporting accuracy also depends on the interpretation of the reporting period. The [monthly sales query](sql/monthly_sales.sql) groups transactions by year and month, while the [supplied dataset](README.md#raw-data-overview) covers January 1 through March 30, 2019. Consequently, the terminal output for March does not explicitly communicate that the observed reporting period ends before the final calendar day of the month.

These limitations illustrate the need to evaluate financial consistency, reporting logic and the interpretation of business metrics throughout the reporting process.

## 3.2 Possible Solutions

Automated reporting verification could be approached through financial control totals, independent calculations and comparisons against previously established expected results.

Schelter et al. [3] describe how data quality requirements can be expressed through measurable constraints and evaluated through automated computations. A related principle appears in the software testing literature, where Barr et al. [8] discuss the use of independently developed implementations to evaluate the correctness of computational results.

Within the Retail Sales Pipeline, these principles could be applied to assess whether SQL reports accurately represent the validated transactions from which they are generated.

Table 3 compares three reporting verification methods that could be implemented within the existing technology stack.

### Table 3. Comparison of Automated Reporting Verification Methods

| Method | Advantages | Limitations |
|---|---|---|
| **A. Aggregate Financial Reconciliation** | Could detect discrepancies between the total sales stored in SQLite and the combined sales reported across branches, months and product lines. Requires relatively limited additional computation and implementation complexity. | Matching aggregate totals cannot identify every classification error or validate reports involving averages, percentages, rankings and filtering conditions. |
| **B. Independent Report Verification** | Could identify discrepancies in individual reporting groups by independently calculating expected results using Python and pandas. Supports the verification of financial amounts, transaction counts, averages, percentages and selected invoice populations [8]. | Requires maintaining separate calculation logic and introduces additional computation and memory requirements. Both implementations could reproduce the same incorrect business assumption. |
| **C. Reference-Based Regression Testing** | Could detect unexpected changes in reporting behavior by comparing query results against independently reviewed expected outputs for controlled datasets. Supports the verification of known business scenarios and boundary conditions. | Requires maintaining reference datasets and expected results. Successful tests on predefined examples cannot establish the accuracy of every future reporting execution. |

As illustrated in Table 3, aggregate financial reconciliation provides a means of evaluating overall financial consistency, while independent report verification allows discrepancies to be investigated at a more detailed level. Reference-based regression testing provides an additional means of identifying unintended changes to established reporting behavior.

The suitability of each method depends on the business metric being evaluated, the level of verification required and the computational resources available.

## 3.3 Proposed Approach

We propose combining **Aggregate Financial Reconciliation (Method A)** with **Independent Report Verification (Method B)** during pipeline execution. Reference-Based Regression Testing (Method C) would provide supplementary verification during software development and maintenance.

The first stage would establish a financial control total using the validated transactions stored in the [SQLite sales table](sql/schema.sql). This total would serve as the reference amount for reporting queries that distribute the complete sales population across mutually exclusive categories.

The [sales by branch](sql/sales_by_branch.sql), [monthly sales](sql/monthly_sales.sql) and [product-line sales](sql/product_line_sales.sql) reports would each be reconciled independently against the database control total. Since every accepted invoice contributes to one branch, one reporting month and one product line, the sum of each report's financial groups should equal the total sales amount stored in SQLite.

Financial reconciliation would use the existing integer monetary representation before conversion into display values. SQLite's aggregate function documentation specifies that `SUM()` returns an integer result when all non-null inputs are integers, subject to its integer range limitations [9]. Retaining the existing representation of monetary amounts in units of 0.0001 would therefore support exact comparisons within the database's supported range.

However, aggregate reconciliation alone would remain insufficient for identifying discrepancies that preserve overall sales totals. An additional verification process would independently calculate expected reporting results using the [accepted invoice export](src/Clean_sales.py#L202-L207) generated during the same pipeline execution.

This approach draws upon the concept of independently derived test oracles discussed by Barr et al. [8]. Python and pandas would provide a separate calculation path through which SQL reporting results could be evaluated without introducing additional software dependencies.

For branch, monthly and product-line reporting, the proposed verification process would compare individual group identifiers, transaction counts where applicable and financial amounts. Missing or unexpected reporting groups would also be identified, even when the overall financial totals remained consistent.

Reports involving percentages, averages and rankings would require verification criteria appropriate to their individual business definitions. Payment percentages would be recalculated using the corresponding invoice counts, while average customer spending would be evaluated using transaction totals and invoice populations. Product-line rankings would be checked against independently calculated sales amounts using the existing alphabetical tie-breaking rule.

Customer rating calculations would require particular attention to missing values. The [existing product-line query](sql/product_line_sales.sql) uses `AVG(rating)` and `COUNT(rating)`, which exclude null ratings in accordance with SQLite's aggregate function behavior [9]. The independent calculation would preserve this treatment and verify both the resulting average and the number of recorded ratings.

Similarly, the low-rated invoice report would be evaluated by comparing the individual invoice identifiers selected by SQL against those independently identified from the accepted dataset. This comparison could detect incorrect filtering conditions even when two reporting outputs contained the same number of records.

The comparison process could use the existing pandas library and its `assert_frame_equal()` functionality to evaluate appropriately aligned reporting results [10]. Integer monetary amounts and transaction counts would require exact agreement, while averages and percentages would follow explicitly defined rounding and comparison rules consistent with their business requirements.

Reporting-period information would also be included alongside monthly results. Displaying the observed transaction date range and the expected reporting period, when available, could help users distinguish complete reporting periods from partial observations. The observed date range alone would remain insufficient to establish transaction completeness.

The proposed verification process would occur before reporting results were released to users. All seven SQL reports would be treated as a single reporting set associated with the same pipeline execution, validated transaction population and reporting period.

Publication would require successful generation of all required reports and completion of the applicable reconciliation checks. If any required comparison failed, the complete reporting set associated with that execution would be withheld, and the discrepancy would be recorded for investigation.

This policy would help prevent users from combining financial information generated during different pipeline executions. The most recently published reporting set would remain available until a subsequent reporting execution satisfied all publication requirements.

A reporting failure occurring after a successful database replacement would leave the newly committed sales records intact. The execution record would distinguish the latest successfully loaded database state from the latest successfully published reporting state, allowing reporting operations to be recovered independently.

Each published reporting set would also communicate its reporting period, execution identifier, transaction completeness status and the verification status of reconstructed financial information. This approach would follow the data quality communication principles described in the Government Data Quality Framework [1], which emphasize providing users with sufficient information to understand the quality and limitations of available data.

Where exceptional authorization had permitted processing without independent completeness confirmation, the published reports would retain the unverified completeness classification established in Section 1.3. Similarly, reconstructed invoice amounts awaiting independent confirmation would remain distinguishable from independently verified amounts, as proposed in Section 2.3.

An important limitation of this approach is that both calculation paths would originate from the same accepted transaction population. Agreement between SQL and pandas could provide evidence of reporting consistency, but it could not independently establish the accuracy or completeness of the original source transactions. These responsibilities would remain dependent on the preceding validation stages.

The proposed approach would preserve the existing Python, pandas and SQLite architecture. Its principal trade-offs would involve maintaining independent calculation logic, defining consistent comparison criteria and managing the additional computational resources required for verification.

If implemented, its effectiveness could be evaluated through controlled reporting scenarios involving deliberately altered filtering conditions, incorrect transaction classifications, omitted reporting groups, inconsistent aggregation rules and missing customer ratings. Evaluation would examine the proportion of introduced discrepancies correctly identified, valid reports incorrectly withheld, financial reconciliation differences and additional execution time and memory consumption.

Establishing automated reporting verification would also introduce an operational consideration. When a reporting discrepancy or processing failure occurs, the pipeline would need to preserve validated information, communicate the execution status and support recovery without unnecessarily repeating previously completed operations.

# Section 4 — Pipeline Reliability, Observability and Recovery

## 4.1 Limitations

The reliability of a data pipeline depends on its ability to complete processing successfully, identify operational failures and recover from interruptions while preserving the integrity of previously validated information.

The existing Retail Sales Pipeline coordinates its processing stages through [main.py](main.py). Data cleaning and database loading are executed sequentially using Python's `subprocess` module, followed by the execution of seven SQL reports.

Both subprocesses use the `check=True` parameter, which raises an exception when a subprocess terminates with a non-zero exit status [11]. This behavior prevents subsequent processing stages from executing when an earlier subprocess fails.

The [SQLite loading process](src/load_sales.py#L38-L57) provides an additional safeguard through transactional database operations. If an insertion fails during the replacement of existing sales records, the transaction is rolled back, preserving the previous database records [2].

However, the database transaction and the subsequent reporting operations have different execution boundaries. Once the database replacement has been committed, a failure during reporting would not automatically reverse the completed database transaction.

Consider a hypothetical scenario in which the [monthly sales query](sql/monthly_sales.sql) becomes unavailable after a successful database load. Under the [current execution sequence](main.py#L31-L73), the branch sales report could already have been displayed before execution stops. The remaining reports would not be generated, and a previously exported `low_rated_invoices.csv` could remain available from an earlier execution.

Consequently, a reporting interruption could create uncertainty regarding which outputs correspond to the most recently processed transactions. A store manager reviewing an existing report may have insufficient information to determine whether it represents the latest successful execution.

The current implementation also provides limited execution history. Although [Python logging](main.py#L10-L29) records processing progress and the cleaning and loading scripts display validation statistics, the pipeline does not maintain a persistent execution record containing unique run identifiers, processing timestamps, stage completion statuses and failure details.

Furthermore, each successful database load replaces the existing sales records. While the pipeline preserves individual transaction lineage through source filenames and row numbers, it does not maintain versioned database snapshots that would allow previously reported financial information to be retrieved directly after subsequent replacements.

Restarting the pipeline through its existing entry point also repeats data cleaning and database loading, even when these operations have already completed successfully and only the reporting stage requires recovery.

As reporting requirements become more frequent or historical comparisons become necessary, these limitations could increase the effort required to investigate discrepancies, reproduce previous results and recover from interrupted executions.

## 4.2 Possible Solutions

Several recovery strategies could be considered to improve the operational reliability of the existing pipeline. These strategies differ in the amount of processing state retained, the computational work required during recovery and the additional maintenance responsibilities introduced.

Köhler et al. [12] investigated workflow fault tolerance through provenance-based recovery, demonstrating how information about previous workflow executions and stored processing states can support the recovery of interrupted computational workflows.

A related principle appears in Oracle Retail Sales Audit documentation [13], where processing statuses are used to identify previously completed units of work and determine which operations require execution following a restart.

Table 4 compares three recovery methods that could be adapted to the existing Retail Sales Pipeline using Python and SQLite.

### Table 4. Comparison of Pipeline Recovery Methods

| Method | Advantages | Limitations |
|---|---|---|
| **A. Controlled Full-Pipeline Recovery** | Allows the complete execution sequence to be repeated using retained input files and established processing rules. Requires relatively limited additional recovery logic. | Repeats previously completed operations. Reproducing an earlier execution requires access to the corresponding input files, processing logic and software environment. |
| **B. Stage-Level Recovery** | Could allow unsuccessful processing stages to be restarted independently while reusing verified outputs from previously completed stages [12], [13]. | Requires reliable execution-state tracking, validation of intermediate outputs and safeguards against reusing incompatible or outdated information. |
| **C. Versioned Database Snapshots** | Could preserve previously validated database states and support historical investigations, restoration and reporting recovery through SQLite's backup functionality [14]. | Requires additional storage, snapshot retention policies and verification of backup integrity. Database snapshots alone cannot identify the execution status of every pipeline stage. |

As illustrated in Table 4, controlled full-pipeline recovery offers the simplest operational model, while stage-level recovery could reduce repeated processing under suitable conditions. Versioned database snapshots address the complementary requirement of preserving historical information and providing a recoverable database state.

The suitability of these methods depends on the cost of repeating completed operations, the importance of historical traceability and the level of operational complexity justified by the existing workload.

## 4.3 Proposed Approach

We propose introducing **Stage-Level Recovery (Method B)** supported by **Versioned Database Snapshots (Method C)** and persistent execution logging. Controlled Full-Pipeline Recovery (Method A) would remain available when previously generated processing outputs cannot be safely reused.

The proposed approach would preserve the existing Python-based execution environment and SQLite database while introducing additional mechanisms for monitoring processing progress, identifying failures and recovering verified execution states.

### Execution Logging and Observability

Observability would be introduced through persistent execution records that provide sufficient information to determine how each pipeline execution progressed and where an interruption occurred.

Python's existing logging framework supports the inclusion of additional contextual information within log records [15]. Extending the [current logging implementation](main.py#L10-L29) could therefore provide execution-level traceability without introducing additional monitoring software.

Each pipeline execution would receive a unique run identifier associated with its input files, processing timestamps, validation results and individual stage statuses. The execution record would distinguish between successful, unsuccessful and incomplete processing stages.

For example, an execution record could indicate that data cleaning and database loading completed successfully while financial reconciliation or SQL reporting remained incomplete. This information could help identify the appropriate recovery action and distinguish successfully published reports from incomplete reporting attempts.

Execution records would contain operational metadata and relevant validation statistics while avoiding unnecessary duplication of individual transaction details or sensitive information.

### Stage-Level Recovery

The theoretical foundation for stage-level recovery follows the workflow recovery principles described by Köhler et al. [12]. Their research examines how recorded execution information and previously preserved processing states can support the continuation of interrupted workflows.

Within the existing pipeline, these principles could be applied by separating data cleaning, database loading, financial reconciliation and reporting into independently executable stages with explicitly defined dependencies.

Initially, stage-level recovery would focus on reporting failures occurring after a successful database load. This would address an existing limitation while limiting the additional complexity associated with recovering intermediate transformation states.

Before database replacement, the proposed implementation would require a persistent validation and authorization record linking the completed validation stages to the accepted dataset awaiting loading.

The existing [data cleaning process](src/Clean_sales.py#L173-L207) produces separate outputs for accepted invoices, rejected records and conflicting transactions. However, the [SQLite loader](src/load_sales.py#L31-L57) currently receives only the accepted invoice export. Consequently, the loader cannot independently determine whether unresolved validation exceptions exist elsewhere in the processing workflow.

To address this limitation, the proposed validation record would contain the pipeline execution identifier, reporting period, source file identifiers, accepted dataset identifier, invoice count, financial control total, mandatory validation results, completeness status and database replacement authorization decision. Where exceptional authorization was required, the record would additionally contain the reviewer identity, decision timestamp and justification.

The accepted dataset would be associated with a content checksum calculated after validation. Before replacing existing sales records, the loader would verify that the dataset being loaded corresponds to the validated content and that the authorization belongs to the intended execution. A missing authorization record, unsuccessful mandatory validation result or mismatch between the validated and supplied datasets would prevent database replacement.

Following successful authorization, the corresponding execution identifier, accepted dataset identifier, completeness status and authorization reference would be stored within the same database transaction as the validated sales records [2]. Successful completion of this transaction would establish a recovery checkpoint linking the committed database state to its supporting validation evidence.

Recording this information transactionally would help address situations in which the database operation completes successfully but execution is interrupted before the external logging process records its completion.

If reporting subsequently failed, the pipeline could verify that the database checkpoint, retained accepted invoice file and intended reporting period correspond to the same execution. Following successful verification, financial reconciliation and reporting could be repeated without requiring the original source files to be cleaned and loaded again.

If the required processing outputs were unavailable, inconsistent or associated with a different execution, the pipeline would revert to controlled full-pipeline recovery using the appropriate source files.

### Versioned Database Snapshots

The proposed recovery process would also preserve previously validated database states through SQLite's existing backup functionality.

SQLite's Online Backup API supports the creation of a consistent database snapshot [14]. Python provides access to this functionality through the `sqlite3.Connection.backup()` method [2], allowing the proposed backup process to remain within the existing technology stack.

Before replacing the current sales records, the pipeline would preserve the previous successfully validated database state. Each retained snapshot would be associated with its corresponding run identifier, creation timestamp, reporting period, invoice count and financial control total.

This approach could support investigations in which previously reported sales figures differ from those produced by a subsequent execution. Historical database snapshots would allow the corresponding transaction records to be examined without requiring the original processing sequence to be reconstructed immediately.

Backup integrity would require verification before a snapshot could be considered suitable for recovery. A retention policy would also be necessary to manage storage consumption as additional database versions accumulate.

### Controlled Report Publication

The proposed recovery process would complement the financial reconciliation mechanisms described in Section 3 by separating report generation, verification and publication into distinct operations.

The [existing reporting implementation](main.py#L31-L73) displays six SQL summaries in the terminal and exports the low-rated invoice report to a CSV file. Although this arrangement supports immediate analysis, the terminal summaries are not retained as independently accessible reporting outputs. Consequently, preserving previously published results would require persistent storage of the complete reporting set.

We propose introducing versioned report storage within the existing local filesystem. Each reporting execution would generate all seven reporting outputs within a separate directory associated with its execution identifier. Reporting retries would use separate attempt identifiers to prevent incomplete recovery operations from overwriting previously published results.

The six terminal summaries could be retained as structured CSV files alongside the existing low-rated invoice export. The terminal would continue providing immediate access to the reporting results by displaying the successfully published outputs.

Each reporting directory would also contain a metadata record identifying the pipeline execution, reporting attempt, observed transaction period, publication eligibility, invoice count, financial control total and individual reconciliation outcomes.

The metadata would additionally preserve the transaction completeness classification proposed in Section 1.3 and the financial verification outcomes proposed in Section 2.3. These could include the number and monetary value of reconstructed invoices awaiting independent confirmation. Such information would allow users to interpret the reporting results within their documented data quality limitations [1].

Once all seven reports had been generated, the pipeline would verify that every required output was present, readable and associated with the intended execution. Publication would proceed only after the applicable financial reconciliation and reporting accuracy checks had completed successfully.

A separate publication record would identify the latest successfully reconciled reporting set. This record could contain the execution identifier, reporting attempt identifier, publication timestamp, reporting period and location of the corresponding reporting directory.

Python's `os.replace()` functionality supports atomic file replacement when the operation succeeds under the applicable filesystem conditions [16]. The proposed implementation could prepare an updated publication record in a temporary file within the same directory and replace the existing publication record after successful verification.

The atomic replacement would apply exclusively to the publication record. Consistency across the seven reporting outputs would depend on completing and preserving the corresponding reporting directory before updating that record. Published reporting directories would remain unchanged while available to users.

Reporting consumers would resolve the publication record once when accessing a reporting set and retrieve all corresponding outputs from the identified directory. This would help prevent individual reports from being retrieved from different executions during a subsequent publication.

If an interruption occurred before the publication record was updated, the previous successfully published reporting set would remain available. Where no previous publication existed, the pipeline would communicate that no completed reporting set was available.

If an interruption occurred after publication but before all terminal summaries had been displayed, the complete reporting outputs would remain accessible through the published reporting directory. The display operation could subsequently be repeated without requiring another database replacement.

The proposed mechanism would preserve the distinction between a successfully committed database state, a successfully reconciled reporting set and the successful presentation of results to users.

### Implementation Trade-offs and Evaluation

The proposed approach would introduce additional responsibilities associated with execution-state management, backup verification, storage retention and recovery decisions. Although these mechanisms could be implemented using the existing Python and SQLite environment, their maintenance requirements would need to be evaluated against the practical benefits of stage-level recovery.

Given the current dataset of 1,000 accepted invoices and the absence of an established performance baseline, the computational advantages of selective recovery remain unverified. A controlled full-pipeline rerun may remain sufficient for some failure scenarios, particularly when the cost of repeating completed operations is relatively low.

If implemented, the proposed mechanisms could be evaluated through controlled interruptions during data cleaning, database loading, financial reconciliation and report publication. Evaluation would examine recovery time, repeated processing operations, preservation of previously validated sales records, consistency between execution records and database states, successful restoration of database snapshots and the prevention of incomplete report publication.

Controlled report publication would introduce additional storage and maintenance requirements because previous reporting outputs and their associated metadata would be retained. A retention policy would therefore be required to determine how long historical reporting sets should remain available. Cleanup operations would need to preserve the currently published reporting set and any reporting versions still required for recovery or investigation.

Publication testing would examine interruptions occurring before report generation was complete, during financial reconciliation, immediately before publication record replacement and immediately after successful publication.

The evaluation would verify whether unsuccessful publication attempts preserved the previous reporting set, whether successfully published outputs remained accessible following interrupted terminal display and whether every report retrieved through the publication record belonged to the same execution and reporting attempt.

Additional scenarios would examine the first pipeline execution, when no previous reporting set existed, and subsequent executions containing unverified transaction completeness or reconstructed financial amounts awaiting independent confirmation.

Expected publication states would be established before each experiment, following the software testing principles discussed by Barr et al. [8]. Evaluation would examine incomplete reporting sets released to users, inconsistencies between publication metadata and reporting contents, successful retrieval of previously published results and the additional storage requirements associated with retaining historical outputs.

The reliability of these mechanisms would ultimately depend on their behavior under both expected and exceptional processing conditions. Systematic automated testing and reproducible execution environments would therefore be necessary to evaluate whether the proposed safeguards operate as intended.

# Section 5 — Automated Testing and Reproducibility

## 5.1 Limitations

The reliability of the Retail Sales Pipeline depends on its ability to produce accurate and consistent results as its processing logic, source datasets and software environment evolve. Automated testing provides a mechanism for evaluating whether existing business rules continue to behave as intended following modifications to the implementation.

The current [automated test suite](tests/) consists of five unit tests and one integration test implemented using pytest. These tests evaluate selected transformation rules, including payment standardization, missing-total recovery, customer rating validation and invoice conflict detection. The integration test additionally evaluates repeated SQLite loading.

Although these tests provide useful evidence regarding individual components, their current coverage leaves several interactions between processing stages outside automated verification.

For example, the [missing-total recovery test](tests/test_money_rules.py) verifies that a tax amount of 5 produces a recovered invoice total of 105 when the financial relationship has already been verified. However, it does not evaluate the preceding decision that determines whether recovery should be permitted across the incoming datasets. Consequently, changes to the [batch-wide financial verification logic](src/Clean_sales.py#L113-L134) could affect recovery behavior without necessarily causing the existing unit test to fail.

A similar limitation exists within the [SQLite integration test](tests/test_safe_rerun.py). The test loads a single sample invoice twice into a temporary database and verifies that the invoice count and total monetary value remain unchanged after each execution.

While these checks provide evidence of repeatable loading under the tested conditions, they do not establish whether every transaction attribute remains consistent. A hypothetical modification that incorrectly assigned the sample invoice to another valid branch could preserve both its monetary value and the total invoice count while altering the resulting branch performance figures.

This limitation relates to the test oracle problem described by Barr et al. [8], which concerns determining whether an observed software output is correct for a given input. The effectiveness of an automated test therefore depends partly on whether its expected results adequately represent the business requirements being evaluated.

The existing test suite also provides limited automated coverage of incomplete input batches, database rollback behavior, SQL reporting accuracy and interactions between data cleaning, database loading and reporting. Although the [README documents separate full-pipeline rerun verification](README.md#rerun-verification), these checks are not currently incorporated into the automated test suite.

An additional consideration concerns the reproducibility of the execution environment. Sandve et al. [17] emphasize the importance of recording software versions, preserving computational procedures and maintaining sufficient information to reproduce previously obtained results.

The current [requirements.txt](requirements.txt) identifies pandas and pytest as project dependencies without specifying their versions. Although the [README documents the verified execution environment](README.md#prerequisites), future installations may resolve different package versions and associated dependencies. Changes in library behavior or compatibility could consequently affect the reproducibility of previously verified results.

These limitations raise an important engineering consideration concerning how the pipeline could systematically verify its business rules, processing interactions and final reporting outputs while maintaining a reproducible execution environment.  

## 5.2 Possible Solutions

Automated testing can be applied at different levels of a data pipeline, ranging from individual transformation functions to the complete execution of a business reporting workflow.

Each testing level provides evidence about different aspects of system behavior. Individual functions can be evaluated using controlled inputs and expected outputs, while interactions between processing stages require additional verification involving the actual components responsible for exchanging and storing information.

The existing pytest framework provides functionality for evaluating multiple input and expected-output combinations through parameterized tests [18]. It also supports the creation of temporary directories for isolated testing environments [19], allowing file-based and database operations to be evaluated without interfering with existing project outputs.

Table 5 compares three testing methods that could be incorporated into the Retail Sales Pipeline using its existing technology stack.

### Table 5. Comparison of Automated Testing Methods

| Method | Advantages | Limitations |
|---|---|---|
| **A. Expanded Unit Testing** | Could systematically evaluate individual transformation functions, financial calculations, validation rules and boundary conditions. Parameterized tests could reduce repetitive test definitions and simplify the evaluation of multiple input scenarios [18]. | Provides limited evidence about interactions between processing stages, database operations and final reporting behavior. |
| **B. Integration and Failure Testing** | Could evaluate interactions between Python scripts, CSV files and SQLite, including transaction rollback, incomplete input handling and processing failures. Temporary environments could isolate test operations from existing reporting data [19]. | Requires additional preparation of representative datasets, database states and controlled failure conditions. |
| **C. End-to-End Regression Testing** | Could evaluate the complete processing workflow and identify unintended changes in validated transactions, financial aggregates and business reporting outputs. | Requires independently established expected results and additional maintenance when business requirements or source datasets change. Failures may require further investigation to identify the responsible processing stage. |

As illustrated in Table 5, the three methods address complementary verification requirements. Unit testing supports the evaluation of individual business rules, integration testing examines the interaction between processing components, and end-to-end regression testing evaluates whether the complete workflow continues to produce the expected business results.

The reliability of these testing methods would also depend on the consistency of their execution environments. The pip documentation describes dependency version pinning as a mechanism for supporting repeatable installations and reducing unexpected changes introduced by newly released package versions [20].

## 5.3 Proposed Approach

We propose combining **Expanded Unit Testing (Method A)**, **Integration and Failure Testing (Method B)** and **End-to-End Regression Testing (Method C)** within the existing pytest framework. These testing methods would be supported by a reproducible Python execution environment and independently reviewed reference datasets.

The proposed approach would extend the current testing implementation while preserving the existing Python, pandas and SQLite architecture. Each testing level would address a distinct set of engineering risks identified throughout the preceding sections.

### Expanded Unit Testing

The first stage would extend the existing unit tests to evaluate a wider range of valid, invalid and boundary input conditions.

The [payment standardization rules](src/payment_rules.py), for example, currently support the conversion of `Paid` to `Cash` and `CC` to `Credit card`, together with the removal of surrounding whitespace. However, the [existing payment test](tests/test_payments.py) evaluates only the conversion of `CC` to `Credit card`.

Using pytest's parameterization functionality [18], multiple payment values and their expected standardized representations could be evaluated through a common test definition. Additional cases could examine whether recognized payment labels remain unchanged and whether unrecognized values remain available for subsequent validation.

Similar testing principles could be applied to customer ratings, invoice identifiers, transaction dates and monetary values. Rating validation could evaluate the permitted boundary values of 1 and 10, values outside the accepted range, missing ratings and nonnumeric entries.

Financial testing would also examine the distinction between missing and invalid monetary information. The proposed tests would evaluate whether recovery occurs only when the required financial conditions are satisfied, whether inconsistent tax relationships disable recovery as intended and whether monetary values requiring unsupported precision are identified before database loading.

Where validation logic is currently embedded within the [data cleaning script](src/Clean_sales.py), individual rules could be separated into independently testable functions while preserving their existing business definitions.

### Integration and Failure Testing

The second stage would expand the existing [SQLite integration test](tests/test_safe_rerun.py) to evaluate interactions between data preparation, database constraints and transaction management.

The current implementation already uses pytest's `tmp_path` fixture to create an isolated testing directory. This mechanism provides a separate temporary directory for each test function [19] and could be extended to support additional database and file-processing scenarios.

One proposed scenario would examine database rollback behavior. A temporary database would first be populated with a known set of valid invoices. A subsequent replacement operation would then be supplied with controlled records designed to trigger a database constraint violation during insertion.

For example, two otherwise valid records containing the same invoice identifier could be supplied directly to the loader to trigger a primary key violation after the replacement transaction had begun. The test would then verify whether the previously stored transactions remained unchanged following the unsuccessful operation.

This scenario would evaluate the transactional protection provided by the [existing SQLite loader](src/load_sales.py#L48-L57), consistent with the rollback behavior documented by the Python Software Foundation [2].

Additional integration tests would examine the proposed safeguards discussed in the preceding sections. These would include unexpectedly empty accepted datasets, unresolved financial discrepancies, incomplete reporting operations and unsuccessful recovery attempts.

Tests involving these proposed safeguards would become applicable following their implementation. Their expected behavior would be defined in advance to provide explicit acceptance criteria for subsequent development.

### End-to-End Regression Testing

The third stage would introduce automated verification of the complete pipeline, beginning with the original CSV inputs and continuing through data cleaning, financial recovery, database loading and SQL reporting.

Regression testing would require reference datasets containing independently established expected results. As discussed by Barr et al. [8], determining the correctness of software behavior requires a reliable basis against which observed outputs can be evaluated.

The existing practice dataset provides several documented transactions that could serve as reference cases. For example, [invoice 849-09-3807](README.md#following-an-invoice-through-the-pipeline) appears twice in the cash sales dataset with a missing transaction total and a recorded tax amount of 30.919.

An end-to-end regression test could verify that this transaction produces exactly one accepted invoice, a recovered total of 649.2990, a stored monetary value of 6,492,990 integer units and an enabled recovery flag. The test could additionally verify that the transaction contributes exactly once to Branch A's reported sales.

Reference cases would also be established for rejected transactions, conflicting invoice identifiers, missing ratings and reporting boundary conditions.

The complete workflow would be executed within an isolated temporary project directory containing the required Python scripts, SQL files and controlled input datasets. This arrangement would account for the [existing project-relative path resolution](main.py#L14-L15) and prevent test executions from replacing the project's reporting database or generated files.

The resulting database records and CSV exports would be compared against independently reviewed expected outputs. The seven SQL reports would also be evaluated according to the reporting definitions and reconciliation criteria established in Section 3.

Repeated executions using identical inputs would be examined at the individual transaction level. Invoice identifiers, financial amounts, branch assignments, recovery flags and other relevant attributes would be compared to determine whether reprocessing preserves the expected business state.

Execution-specific metadata, such as run identifiers and timestamps, would be evaluated separately because these values would be expected to change between executions.

### Reproducible Execution Environment

The proposed testing strategy would also address the reproducibility of the software environment in which the pipeline is executed.

Sandve et al. [17] recommend preserving information about the computational procedures and software versions associated with previously generated results. Applying these principles to the Retail Sales Pipeline would involve documenting the Python interpreter, SQLite runtime, installed dependencies, source code revision and input dataset versions associated with each formal evaluation.

A version-controlled dependency specification could be generated from a verified, isolated Python environment. Following the repeatable installation practices documented by pip [20], this specification would record the exact versions of direct and transitive dependencies required to reproduce the evaluated environment.

The existing requirements file could continue identifying the project's primary dependencies, while a separate pinned dependency specification could preserve the environment used for formal testing.

Since the SQLite runtime is associated with the Python installation, its version would also be recorded independently of the Python package dependency specification.

Dependency updates would be evaluated through the automated test suite before a revised environment was accepted as a new reference configuration. This would allow software maintenance to continue while preserving the ability to investigate differences between execution environments.

### Implementation Trade-offs and Evaluation

The proposed testing strategy would introduce additional development and maintenance responsibilities. Reference datasets would require periodic review, expected results would need to remain consistent with approved business requirements, and integration and end-to-end tests would require additional execution time and temporary storage.

Furthermore, increasing the number of automated tests would not independently establish the correctness of the pipeline. The effectiveness of the test suite would depend on the relevance of its scenarios, the accuracy of its expected results and its ability to identify meaningful processing errors.

If implemented, the proposed approach could be evaluated by introducing controlled defects into isolated copies of the processing logic and examining whether the automated tests identify the resulting discrepancies. Evaluation could include incorrect financial calculations, duplicate transaction acceptance, invalid branch assignments, unintended reporting changes and unsuccessful database recovery.

Additional evaluation criteria would include the proportion of introduced defects detected, valid processing scenarios incorrectly rejected, consistency of business outputs across repeated executions, successful recreation of documented software environments and the execution time required by each testing level.

Establishing these automated testing capabilities would provide a foundation for systematically evaluating the proposed engineering improvements. A controlled evaluation methodology would subsequently be required to establish the original implementation's performance baseline, compare alternative implementations and document the resulting evidence.

# Section 6 — Proposed Validation and Documentation

## 6.1 Establishing the Performance Baseline

The existing pipeline provides a functional reference against which future improvements could be evaluated. However, a controlled performance baseline has yet to be established.

The [documented pipeline results](README.md#expected-output) provide several reference values for evaluating correctness. The supplied datasets contain 1,002 input records, from which the pipeline produces 1,000 validated invoices and total tax-inclusive sales of 322,966.7490. The [independent financial verification](README.md#independent-financial-verification) also confirms that all 21 recovered invoice totals matched their original transaction amounts.

These results would provide initial correctness checks for the supplied datasets. The execution time reported in the [existing test results](README.md#run-the-tests) measures the automated test suite and therefore cannot establish the end-to-end execution time of the pipeline.

We propose establishing a performance baseline by evaluating the original implementation under controlled conditions before introducing any modifications.

Kalibera and Jones [21] emphasize the importance of accounting for measurement variability when conducting software performance evaluations. Following this principle, the original pipeline would be executed repeatedly to characterize its execution time and memory consumption under comparable conditions.

End-to-end execution time could be measured using Python's `time.perf_counter_ns()`, which provides a high-resolution performance counter suitable for measuring elapsed time [22]. Measurement would begin immediately before launching [main.py](main.py) and conclude when the pipeline process terminates.

Initial database creation and subsequent database replacement would be evaluated separately because they represent different operating conditions.

The resulting measurements would establish a reference for determining the computational costs associated with the proposed improvements.

## 6.2 Experimental Design

We propose a controlled comparative evaluation of the original and revised implementations.

Where technically feasible, each improvement would first be evaluated independently to examine its contribution to pipeline behavior. A subsequent evaluation would examine the combined implementation to identify potential interactions between improvements.

Both implementations would use identical input datasets, hardware, operating systems, Python versions, dependency versions and initial database conditions. Each experimental run would operate within an isolated project directory to prevent generated files from influencing subsequent measurements.

The execution order of the original and revised implementations would be randomized within matched experimental conditions. This approach would follow the principles of randomized block designs, which aim to reduce the influence of external sources of variation when comparing treatments [23].

Preliminary measurements would help determine an appropriate number of repetitions based on the observed variability. Warm-up executions would be recorded separately from measured trials.

The evaluation would examine three categories of experimental conditions.

**Normal operating conditions** would use the existing [cash sales](data/raw/cash_sales.csv) and [electronic payment](data/raw/electronic_payments.csv) datasets to verify that the proposed improvements preserve previously validated business results.

**Controlled failure conditions** would introduce deliberately constructed scenarios into isolated copies of the datasets and pipeline environment. These scenarios could include missing transactions, empty input files, inconsistent financial values, conflicting invoice identifiers, database insertion failures and interrupted report generation.

For example, a transaction could be deliberately removed from a controlled dataset while retaining an independently established record of the expected invoice count and sales amount. This would allow the proposed completeness controls to be evaluated against a known discrepancy. The expected outcome would be the identification of the discrepancy, suspension of database replacement and preservation of previously validated sales records.

Additional experiments would examine the database replacement authorization policy proposed in Section 1.3. Both complete and deliberately incomplete datasets would be evaluated without independent source control totals to determine whether the pipeline consistently classifies their completeness as unverified and suspends automatic replacement.

Controlled authorization scenarios would subsequently examine whether an explicitly approved dataset could proceed while retaining its unverified completeness status. Separate scenarios would verify that exceptional authorization cannot override failed mandatory validation checks, unresolved financial discrepancies or known differences against available control totals.

The evaluation would also examine missing authorization records, authorization records associated with previous executions and accepted datasets modified after validation. Each scenario would determine whether the loader prevents unauthorized replacement and preserves the previously committed sales records.

Expected database contents, authorization decisions, completeness classifications and publication states would be established independently before each experiment, following the testing principles discussed by Barr et al. [8]. The observed outcomes would then be compared against these expectations to evaluate the effectiveness of the proposed authorization mechanism.

Financial recovery experiments would additionally examine whether the proposed validation mechanisms could identify inaccurate reconstructed invoice totals when aggregate financial information remained unchanged.

Following the principle of independently established expected outcomes discussed by Barr et al. [8], the original transaction amounts would be retained separately from the controlled input datasets and used as reference values during evaluation.

The first experiment would introduce an incorrect positive tax amount into an invoice containing a missing total. The evaluation would examine whether the resulting reconstructed amount satisfied the existing financial relationship and whether independent invoice-level verification identified the discrepancy.

The second experiment would reproduce the hypothetical offsetting financial errors described in Section 2.3 using controlled copies of invoices `885-56-0389` and `541-89-9860`. The tax amount of one transaction would be increased by 1.0000, while the other would be decreased by the same amount.

The evaluation would examine whether aggregate financial reconciliation continued to produce matching sales totals and whether independent invoice-level verification identified both incorrect recovered amounts. The expected protective behavior would include recording both discrepancies, suspending database replacement and preserving the previously validated database state.

A further experiment would examine the same financial conditions without providing independent invoice-level evidence to the pipeline. The original transaction values would remain available exclusively to the evaluator. This arrangement would allow the evaluation to determine whether the pipeline correctly retained the reconstructed status and avoided classifying unsupported financial values as independently verified.

An unchanged copy of the original dataset would serve as a control condition to examine whether the proposed verification process incorrectly identified discrepancies in previously confirmed invoice totals.

Evaluation would record the number of correctly identified financial discrepancies, undetected incorrect recoveries, valid recoveries incorrectly flagged for investigation and reconstructed transactions remaining without independent confirmation.

**Increasing data volumes** would examine how execution time and memory consumption change as the number of transactions increases. Larger synthetic datasets would preserve the existing schema, financial relationships and representative data quality conditions.

New transactions would require distinct invoice identifiers because the existing [duplicate removal process](src/Clean_sales.py#L81-L88) could otherwise remove replicated records and distort the effective workload.

Expected outcomes would be established independently before each experiment. This follows the software testing principle of establishing a reliable basis for distinguishing correct behavior from incorrect behavior, commonly referred to as the test oracle problem [8].

## 6.3 Evaluation Metrics

The proposed evaluation would examine whether the improvements strengthen data quality, financial integrity and operational reliability while maintaining acceptable computational requirements.

Table 6 presents the evaluation metrics and measurement methods proposed for the existing pipeline.

### Table 6. Proposed Pipeline Evaluation Metrics

| Evaluation Metric | Purpose | Measurement Method |
|---|---|---|
| Data completeness | Determine whether incomplete transaction batches are identified. | Compare received invoice counts and monetary totals against independently established control figures. Record detected omissions, missed discrepancies and unverified batches. |
| Validation accuracy | Evaluate whether the pipeline distinguishes valid transactions from invalid transactions. | Compare validation decisions against predefined expected outcomes. Record incorrectly accepted and incorrectly rejected transactions. |
| Financial recovery accuracy | Verify the correctness of reconstructed invoice totals. | Compare recovered amounts against independently known invoice values at four-decimal precision. Record incorrect recoveries and cases requiring review. |
| Data reconciliation | Verify consistency between processing stages and reporting outputs. | Compare individual invoice records, transaction counts, monetary totals and grouped report results against independently established expectations. |
| Idempotency | Determine whether repeated execution preserves business results. | Execute the pipeline repeatedly with identical inputs and compare stored sales records, CSV contents and SQL report results. |
| Failure recovery | Evaluate whether failures preserve valid data and allow reliable recovery. | Introduce controlled failures at different processing stages. Verify database integrity, report consistency, recovery outcomes and elapsed recovery time. |
| Logging and traceability | Determine whether processing decisions and failures can be reconstructed. | Inspect whether recorded events identify the affected execution, processing stage, validation outcome and failure cause. |
| Automated test effectiveness | Evaluate whether the expanded test suite detects known defects. | Introduce predefined defects into isolated implementation copies and measure how many are detected by the original and expanded test suites. |
| Execution time | Quantify the processing cost of the proposed improvements. | Measure end-to-end elapsed time across repeated executions under equivalent conditions. |
| Memory consumption | Evaluate the memory requirements of the pipeline. | Monitor memory consumption across the main process and active subprocesses throughout execution. |
| Scalability | Examine how processing requirements change as transaction volume increases. | Compare execution time, memory consumption and correctness across progressively larger controlled datasets. |

The metrics in Table 6 would be interpreted together because an improvement in one measurement could introduce additional costs or limitations elsewhere.

For example, additional reconciliation checks could increase execution time while reducing the likelihood of publishing inconsistent financial results. The evaluation would examine whether the additional processing requirements are justified by the resulting improvements in data integrity.

Financial reconciliation would extend beyond aggregate sales totals. An invoice assigned to an incorrect branch could preserve overall sales while producing inaccurate branch-level reports. Consequently, the evaluation would compare individual records and the results of all seven [SQL reports](README.md#sql-reports).

Recovery testing would also distinguish between failures occurring during [database replacement](src/load_sales.py#L48-L57) and failures occurring during [report generation](main.py#L31-L73). A database insertion failure would be evaluated by verifying whether previously validated sales records remain intact. A reporting failure following a successful database commit would be evaluated by determining whether incomplete or inconsistent reporting outputs could reach users.

Recovery time would be measured from the removal of the failure condition until the complete reporting outputs have been regenerated and verified. Unsuccessful recovery attempts would be recorded separately.

Memory measurements would account for the existing subprocess-based execution model. On supported Linux environments, proportional set size (PSS) could be obtained through the `/proc` filesystem, which accounts for memory shared between processes [24].

Memory consumption would be sampled across the main process and its active subprocesses at consistent intervals. The highest observed combined value would be reported, together with the sampling interval and the possibility of missing short-lived memory peaks.

Execution time and memory measurements would be summarized using the median and interquartile range to describe typical behavior and measurement variability. Differences between matched executions would also be reported.

All attempted executions would remain part of the evaluation record, including failed validations, unexpected failures and unsuccessful recovery attempts. Performance comparisons would distinguish successful equivalent workloads from executions that terminated early.

## 6.4 Documentation and Reproducibility

A reliable evaluation would require sufficient documentation for another developer to reproduce the experimental conditions, examine the underlying evidence and independently assess the conclusions.

Sandve et al. [17] emphasize the importance of preserving computational procedures, software versions, intermediate results and the relationship between reported findings and the processes that produced them.

Following these principles, we propose maintaining a separate evaluation record containing the Git commit identifiers of both implementations, dataset versions, dependency versions, hardware specifications, operating system details, database initialization conditions and execution commands.

Each experimental run would receive a unique identifier linking its input dataset, configuration, expected behavior, observed results and generated outputs. Synthetic datasets would include their generation procedures and random seeds where applicable.

Controlled failure scenarios would document the condition introduced, the affected processing stage, the expected protective behavior, the observed outcome and the recovery procedure. Any required manual intervention would also be recorded.

Raw measurements would be retained alongside summarized results so that another developer could examine individual executions and reproduce the reported calculations. Logs and supporting evidence would be reviewed before publication to prevent the disclosure of sensitive information.

The final evaluation would present both favorable and unfavorable findings, including additional processing costs, unresolved discrepancies, unsuccessful recovery attempts and limitations of the experimental design.

The scope of the conclusions would remain limited to the datasets, software versions, hardware and operating conditions examined. Results obtained from synthetic datasets would require further evaluation before being generalized to larger operational environments.

Ultimately, the proposed improvements would be evaluated according to their ability to preserve accurate financial information, prevent incomplete or inconsistent data from entering business reports, support reliable recovery and maintain reproducible processing behavior within the existing Python, pandas and SQLite architecture.

Until these experiments are conducted, the effectiveness and computational costs of the proposed improvements remain unverified.

---
# References
[1] Government Data Quality Hub, “The Government Data Quality Framework,” GOV.UK, Dec. 3, 2020. Accessed Dec. 30, 2026.

[2] Python Software Foundation, “sqlite3 — DB-API 2.0 interface for SQLite databases,” Python 3.14 Documentation, sec. “How to use the connection context manager.” Accessed Dec. 30, 2026.

[3] S. Schelter, D. Lange, P. Schmidt, M. Celikel, F. Biessmann, and A. Grafberger, “Automating Large-Scale Data Quality Verification,” Proceedings of the VLDB Endowment, vol. 11, no. 12, pp. 1781–1794, 2018, doi: 10.14778/3229863.3229867.

[4] W. Fan, “Data Quality: Theory and Practice,” in Web-Age Information Management, Lecture Notes in Computer Science, vol. 7418, Springer, 2012, pp. 1–16, doi: 10.1007/978-3-642-32281-5_1.

[5] Oracle Corporation, “Sales Audit Overview,” Oracle Retail Merchandising Foundation Cloud Service, Oracle Retail Sales Audit Documentation. Accessed Dec. 30, 2026.

[6] Python Software Foundation, “decimal — Decimal Fixed-Point and Floating-Point Arithmetic,” Python 3.14 Documentation, sec. “Decimal FAQ.” Accessed Dec. 31, 2026.

[7] W. Fan, F. Geerts, X. Jia, and A. Kementsietsidis, “Conditional Functional Dependencies for Capturing Data Inconsistencies,” ACM Transactions on Database Systems, vol. 33, no. 2, art. 6, pp. 1–48, 2008, doi: 10.1145/1366102.1366103.

[8] E. T. Barr, M. Harman, P. McMinn, M. Shahbaz, and S. Yoo, “The Oracle Problem in Software Testing: A Survey,” IEEE Transactions on Software Engineering, vol. 41, no. 5, pp. 507–525, 2015, doi: 10.1109/TSE.2014.2372785.

[9] SQLite, “Built-in Aggregate Functions,” SQLite Documentation. Accessed Dec. 31, 2026.

[10] pandas Development Team, “pandas.testing.assert_frame_equal,” pandas API Reference. Accessed Dec. 31, 2026.

[11] Python Software Foundation, “subprocess — Subprocess Management,” Python 3.14 Documentation. Accessed Dec. 31, 2026.

[12] S. Köhler, S. Riddle, D. Zinn, T. McPhillips, and B. Ludäscher, “Improving Workflow Fault Tolerance through Provenance-Based Recovery,” in Scientific and Statistical Database Management, Lecture Notes in Computer Science, vol. 6809, Springer, 2011, pp. 207–224, doi: 10.1007/978-3-642-22351-8_12.

[13] Oracle Corporation, “Sales Audit — Restart/Recovery,” Oracle Retail Merchandising Foundation Cloud Service. Accessed Dec. 31, 2026.

[14] SQLite, “SQLite Online Backup API,” SQLite Documentation. Accessed Dec. 31, 2026.

[15] Python Software Foundation, “Logging Cookbook — Adding Contextual Information to Your Logging Output,” Python 3.14 Documentation. Accessed Dec. 31, 2026.

[16] Python Software Foundation, “os — Miscellaneous Operating System Interfaces,” Python 3.14 Documentation, sec. “os.replace.” Accessed Dec. 31, 2026.

[17] G. K. Sandve, A. Nekrutenko, J. Taylor, and E. Hovig, “Ten Simple Rules for Reproducible Computational Research,” PLoS Computational Biology, vol. 9, no. 10, art. e1003285, Oct. 2013, doi: 10.1371/journal.pcbi.1003285.

[18] pytest Development Team, “How to Parametrize Fixtures and Test Functions,” pytest Documentation. Accessed Dec. 31, 2026.

[19] pytest Development Team, “How to Use Temporary Directories and Files in Tests,” pytest Documentation. Accessed Dec. 31, 2026.

[20] Python Packaging Authority, “Repeatable Installs,” pip Documentation. Accessed Dec. 31, 2026.

[21] T. Kalibera and R. Jones, “Rigorous Benchmarking in Reasonable Time,” in Proceedings of the 2013 International Symposium on Memory Management, 2013, pp. 63–74, doi: 10.1145/2464157.2464160.

[22] Python Software Foundation, “time — Time Access and Conversions,” Python 3.14 Documentation, sec. “time.perf_counter_ns().” Accessed Dec. 31, 2026.

[23] National Institute of Standards and Technology, “Randomized Block Designs,” NIST/SEMATECH e-Handbook of Statistical Methods, sec. 5.3.3.2. Accessed Dec. 31, 2026.

[24] Linux Kernel Documentation, “The /proc Filesystem,” The Linux Kernel Documentation, sec. 1.1. Accessed Dec. 31, 2026.
