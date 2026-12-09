"""Unit tests for Decimal rendering in format_table_data - no database required."""
from decimal import Decimal

from mcp_postgresql_ops.functions import format_table_data


def test_single_row_decimal_has_no_exponent():
    out = format_table_data([{"total_dead_tuples": Decimal("5E+4")}])
    assert out == "total_dead_tuples: 50000"


def test_multi_row_decimal_has_no_exponent():
    rows = [
        {"total_live_tuples": Decimal("4E+4"), "ratio": Decimal("55.56")},
        {"total_live_tuples": Decimal("12"), "ratio": Decimal("0.10")},
    ]
    lines = format_table_data(rows).split("\n")
    assert lines[2] == "40000 | 55.56"
    assert lines[3] == "12 | 0.10"


def test_decimal_nan_is_left_alone():
    assert format_table_data([{"x": Decimal("NaN")}]) == "x: NaN"
