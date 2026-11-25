import pandas as pd
import re
import csv
from rating_rules import valid_rating
from payment_rules import standardize_payment
from money_rules import recover_missing_totals
from decimal import Decimal, InvalidOperation
from invoice_rules import find_invoice_conflicts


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

def parse_money(text):
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return amount if amount.is_finite() else None

def valid_invoice_id(value):
    if not isinstance(value, str):
        return False
    return re.fullmatch(r"[0-9]{3}-[0-9]{2}-[0-9]{4}", value) is not None

def valid_category(values, allowed):
    return values.isin(allowed)

def parse_sale_dates(values):
    return pd.to_datetime(values, format="%m/%d/%Y", errors="coerce")

def valid_total(values):
    return values.notna() & values.gt(0)

def tax_matches_total(tax, total):
    expected = tax * 21
    return tax.notna() & total.notna() & total.eq(expected)


allowed_categories = {
    "branch": {"A", "B", "C"},
    "customer_type": {"Regular", "VIP"},
    "gender": {"Female", "Male"},
    "payment": {"Cash", "Credit card", "Ewallet"},
    "product_line": {
        "Electronic accessories", "Fashion accessories", "Food and beverages",
        "Health and beauty", "Home and lifestyle", "Sports and travel",
    },
}


prepared_files = []

rows_checked = 0
total_mismatches = 0
raw_rows = 0
within_file_copies = 0


for filename in ["cash_sales.csv", "electronic_payments.csv"]:
    sales = read_sales(filename)

    sales["Payment"] = standardize_payment(sales["Payment"], filename)
    print(filename, sales["Payment"].value_counts().to_dict())

    # Duplicate removal
    business_field = sales.columns.drop(["source_file", "source_row"]).tolist()
    rows_before = len(sales)
    sales = sales.drop_duplicates(subset=business_field, keep="first")
    removed = rows_before - len(sales)
    raw_rows += rows_before
    within_file_copies += removed
    print(f"{filename} | Duplicate remove: {removed} | Rows remaining: {len(sales)}")

    sales.columns = [name.lower().replace(" ", "_").replace("%", "_percent") for name in sales.columns]
    print(filename, sales.columns.tolist())

    parsed_date = parse_sale_dates(sales["date"])
    sales["sale_date"] = parsed_date.dt.strftime("%Y-%m-%d")
    sales["date_valid"] = parsed_date.notna()
    print(filename, "invalid dates:", (~sales["date_valid"]).sum())
    print(sales[["invoice_id", "date", "sale_date"]].head(1))

    rating_text = sales["rating"].str.strip()
    blank_rating = rating_text == ""
    sales["rating_value"] = pd.to_numeric(rating_text, errors="coerce")
    sales["rating_parse_error"] = (~blank_rating) & sales["rating_value"].isna()
    print(filename, "blank ratings:", blank_rating.sum(), "Unreadable Ratings: ", sales["rating_parse_error"].sum())

    for field in ["tax_5_percent", "total"]:
        raw = sales[field].str.strip()
        values = raw.map(parse_money)
        sales[field + "_value"] = values
        invalid = (raw != "") & values.isna()
        sales[field + "_parse_error"] = invalid
        print(filename, field, "blank:", (raw == "").sum(), "unreadable:", invalid.sum())

    complete = sales.dropna(subset=["tax_5_percent_value", "total_value"])
    matches = tax_matches_total(complete["tax_5_percent_value"], complete["total_value"])
    mismatches = (~matches).sum()
    print(filename, "checked:", len(complete), "mismatches:", mismatches)

    rows_checked += len(complete)
    total_mismatches += mismatches

    blank_total = sales["total"].str.strip().eq("")
    valid_tax = sales["tax_5_percent_value"].gt(0)
    candidates = sales.loc[blank_total & valid_tax]
    prepared_files.append((filename, sales, candidates.index))

    print(filename, "recovery candidates:", len(candidates))
    print(candidates[["source_row", "invoice_id", "tax_5_percent_value"]].head(1))

tax_rule_verified = rows_checked > 0 and total_mismatches == 0
print("Checked:", rows_checked, "| Mismatches:", total_mismatches, "| Verified:", tax_rule_verified)

for filename, batch, candidate_rows in prepared_files:
    recover_missing_totals(batch, candidate_rows, tax_rule_verified)
    print(filename, "totals recovered:", batch["total_recovered"].sum())
    batch["invoice_id_valid"] = batch["invoice_id"].map(valid_invoice_id)
    print(filename, "invalid invoice IDs:", (~batch["invoice_id_valid"]).sum())
    batch["total_valid"] = valid_total(batch["total_value"])
    print(filename, "invalid totals:", (~batch["total_valid"]).sum())
    batch["tax_total_valid"] = tax_matches_total(batch["tax_5_percent_value"], batch["total_value"])
    print(filename, "inconsistent amounts:", (~batch["tax_total_valid"]).sum())
    batch["rating_valid"] = valid_rating(batch["rating_value"], batch["rating_parse_error"])
    print(filename, "invalid ratings:", (~batch["rating_valid"]).sum())
    ratings = batch.loc[batch["rating_valid"], "rating_value"]
    print(filename, "average rating:", round(ratings.mean(), 2), "| observed:", ratings.count(), "| invoices checked:", len(batch))

    for field, allowed in allowed_categories.items():
        valid = valid_category(batch[field], allowed)
        batch[field + "_valid"] = valid
        print(filename, field, "invalid labels:", (~valid).sum())

batches = [batch for _, batch, _ in prepared_files]
all_sales = pd.concat(batches, ignore_index=True)
print("Combined invoice rows:", len(all_sales))

invoice_fields = [
    "invoice_id", "date", "branch", "customer_type", "gender",
    "product_line", "tax_5_percent", "total", "payment", "rating",
]
cross_file_copies = all_sales.duplicated(subset=invoice_fields, keep="first")
print("Additional duplicate copies:", cross_file_copies.sum())
all_sales = all_sales.loc[~cross_file_copies].copy()

repeated_id, conflict_mask = find_invoice_conflicts(all_sales)
print("Rows with repeated invoice IDs:", repeated_id.sum())
review_fields = ["source_file", "source_row", *invoice_fields]
conflicts = all_sales.loc[conflict_mask, review_fields].copy()
conflicts["reason"] = "Same invoice ID has different invoice details"
conflicts.to_csv("data/clean/review_conflicts.csv", index=False)

remaining_sales = all_sales.loc[~conflict_mask].copy()
print("Conflict rows:", len(conflicts))

rule_columns = [
    "invoice_id_valid", "date_valid", "total_valid", "tax_total_valid",
    "rating_valid", "branch_valid", "customer_type_valid", "gender_valid",
    "payment_valid", "product_line_valid",
]
passes_all = remaining_sales[rule_columns].all(axis=1)
accepted = remaining_sales.loc[passes_all].copy()
rejected = remaining_sales.loc[~passes_all].copy()
print("Accepted:", len(accepted), "| Rejected:", len(rejected))

reasons = []
for _, row in rejected.iterrows():
    failed = [rule.removesuffix("_valid") for rule in rule_columns if not row[rule]]
    reasons.append("Failed checks: " + ", ".join(failed))

rejected["reason"] = reasons
rejected.to_csv(
    "data/clean/rejected_rows.csv",
    columns=[*review_fields, "reason"],
    index=False,
)

duplicate_copies = within_file_copies + cross_file_copies.sum()
accounted = len(accepted) + duplicate_copies + len(rejected) + len(conflicts)
print(f"Raw rows: {raw_rows} | Accounted for: {accounted}")

if accounted != raw_rows:
    raise ValueError(f"Row count mismatch: input {raw_rows}, accounted for {accounted}")

load_columns = [
    "invoice_id", "sale_date", "branch", "customer_type", "gender",
    "product_line", "payment", "tax_5_percent_value", "total_value",
    "rating_value", "total_recovered", "source_file", "source_row",
]
accepted.to_csv("data/clean/accepted_sales.csv", columns=load_columns, index=False)