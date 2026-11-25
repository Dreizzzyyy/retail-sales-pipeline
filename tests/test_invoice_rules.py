import pandas as pd
from src.invoice_rules import find_invoice_conflicts


def test_both_versions_of_conflicting_invoice_are_flagged():
    sales = pd.DataFrame({
        "invoice_id": ["123-45-6789", "123-45-6789", "456-78-9012"],
        "branch": ["A", "B", "A"],
        "invoice_id_valid": [True, True, True],
    })

    repeated, conflicts = find_invoice_conflicts(sales)

    assert repeated.tolist() == [True, True, False]
    assert conflicts.tolist() == [True, True, False]