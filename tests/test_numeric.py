from decimal import Decimal

from app.validation.numeric import (
    normalize_numeric_value,
    numeric_values_equal,
    quantize_money,
    quantize_percentage,
)


def test_money_rounds_half_up_to_two_places():
    assert quantize_money("9025222.084") == Decimal("9025222.08")
    assert quantize_money("1.005") == Decimal("1.01")


def test_count_remains_an_integer():
    value = normalize_numeric_value("41", unit="customers")
    assert value == Decimal("41") and value.as_tuple().exponent == 0


def test_percentage_has_independent_precision():
    assert quantize_percentage("4.775") == Decimal("4.78")
    assert normalize_numeric_value("0.123456", unit="ratio") == Decimal("0.1235")


def test_numeric_equality_requires_explicit_precision():
    assert numeric_values_equal("1.005", "1.01", Decimal("0.01"))
    assert not numeric_values_equal("1.00", "1.02", Decimal("0.01"))
