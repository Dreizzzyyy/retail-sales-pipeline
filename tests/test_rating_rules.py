import pandas as pd
from src.rating_rules import valid_rating


def test_blank_rating_is_accepted():
    # Arrange
    sales = pd.DataFrame({
        "rating_value": [float("nan")],
        "rating_parse_error": [False],
    })

    # Act
    result = valid_rating(sales["rating_value"], sales["rating_parse_error"])

    # Assert
    assert result.tolist() == [True]

def test_rating_11_is_rejected():
    sales = pd.DataFrame({
        "rating_value": [11],
        "rating_parse_error": [False],
    })

    result = valid_rating(sales["rating_value"], sales["rating_parse_error"])

    assert result.tolist() == [False]