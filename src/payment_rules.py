payment_aliases = {
    "cash_sales.csv": {"Paid": "Cash"},
    "electronic_payments.csv": {"CC": "Credit card"},
}

def standardize_payment(values, filename):
    return values.str.strip().replace(payment_aliases[filename])