"""Tests for app.core.validation input parsing helpers."""
from decimal import Decimal

import pytest

from app.core.validation import InputValidationError, parse_positive_decimal, parse_positive_int


class TestParsePositiveInt:
    def test_valid_integer(self):
        assert parse_positive_int("12345", "NR-ARFCN") == 12345

    def test_zero_is_valid(self):
        assert parse_positive_int("0", "NR-ARFCN") == 0

    def test_empty_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_int("", "NR-ARFCN")

    def test_non_numeric_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_int("abc", "NR-ARFCN")

    def test_float_text_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_int("123.4", "NR-ARFCN")

    def test_negative_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_int("-5", "NR-ARFCN")


class TestParsePositiveDecimal:
    def test_valid_decimal(self):
        assert parse_positive_decimal("3300.5", "Frequency") == Decimal("3300.5")

    def test_integer_text_is_valid(self):
        assert parse_positive_decimal("100", "Frequency") == Decimal("100")

    def test_empty_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_decimal("", "Frequency")

    def test_non_numeric_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_decimal("not-a-number", "Frequency")

    def test_negative_raises(self):
        with pytest.raises(InputValidationError):
            parse_positive_decimal("-1.5", "Frequency")
