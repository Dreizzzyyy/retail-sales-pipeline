import pandas as pd
from src.payment_rules import standardize_payment


def test_cc_becomes_credit_card():
    sales = pd.DataFrame({"Payment": ["CC"]})  # Arrange
    result = standardize_payment(sales["Payment"], "electronic_payments.csv")  # Act
    assert result.tolist() == ["Credit card"]  # Assert