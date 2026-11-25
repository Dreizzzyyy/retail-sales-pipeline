import pandas as pd

ids_by_file = {}

for filename in ["cash_sales.csv", "electronic_payments.csv"]:
    sales = pd.read_csv(f"data/raw/{filename}", dtype=str, keep_default_na=False)
    ids_by_file[filename] = set(sales["Invoice ID"]) 
    print(filename, sales.columns.tolist())
    print(f"{filename} has {len(sales)} raw rows")
    duplicate_copies = sales.duplicated().sum()
    print(f"{filename} | exact duplicate copies: {duplicate_copies}")
    id_counts = sales["Invoice ID"].value_counts()
    repeated_ids = id_counts[id_counts > 1]
    print(f"{filename} | repeated IDs: {repeated_ids.to_dict()}")
    payments_counts = sales["Payment"].value_counts()
 
    for label, count in payments_counts.items():
        print(filename, repr(label), count)

    dates = pd.to_datetime(sales["Date"], format = "%m/%d/%Y")
    print(filename, "date range:", dates.min().date(), "to", dates.max().date())  

    for field in ["Tax 5%", "Total", "Rating"]:
        text = sales[field].str.strip()
        numbers = pd.to_numeric(text[text != ""], errors="raise")
        print(filename, field, "Range:", numbers.min(), "to", numbers.max())

    for category in ["Branch", "Customer type", "Gender", "Product line"]:
        labels = sorted(sales[category].unique())
        print(filename, category, labels)

    for column in sales.columns:
        is_blank = sales[column].str.strip() == ""
        print(f"{column}: {is_blank.sum()} blank")

Shared_ids = ids_by_file["cash_sales.csv"] & ids_by_file["electronic_payments.csv"]
print(f"Invoice ID shared between files:", len(Shared_ids))