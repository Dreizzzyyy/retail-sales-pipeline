from decimal import Decimal

import pandas as pd
from src.money_rules import recover_missing_totals


def test_tax_5_recovers_total_105():
    # Arrange
    sales = pd.DataFrame({
        "tax_5_percent_value": [Decimal("5")],
        "total_value": [None],
    })

    # Act — sales.index selects our one example invoice
    recover_missing_totals(sales, sales.index, tax_rule_verified=True)

    # Assert
    assert sales.loc[0, "total_value"] == Decimal("105")
    assert sales.loc[0, "total_recovered"]