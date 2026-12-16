"""Offline tests of the pandas and validation helpers.

The helpers that do their work on GEE are tested in test/live/test_gee_utils.py.
"""
import pandas as pd
import pytest

from pridec_gee.gee.utils import _format_df, validate_variables


def test_validate_variables_accepts_subset():
    validate_variables(["a"], ["a", "b"])


def test_validate_variables_accepts_empty_list():
    validate_variables([], ["a", "b"])


def test_validate_variables_lists_invalid_and_allowed():
    with pytest.raises(ValueError) as error:
        validate_variables(["z", "a", "y"], ["b", "a"])

    assert "Invalid variables specified: ['y', 'z']" in str(error.value)
    assert "Allowed variables: ['a', 'b']" in str(error.value)


def test_format_df_reshapes_to_one_row_per_value():
    wide = pd.DataFrame({
        "orgUnit": ["A", "B"],
        "period": ["202501", "202501"],
        "var1": [1.0, 2.0],
        "var2": [3.0, 4.0],
    })

    output = _format_df(wide)

    assert list(output.columns) == ["orgUnit", "period", "dataElement", "value"]
    assert output.to_dict(orient="records") == [
        {"orgUnit": "A", "period": "202501", "dataElement": "var1", "value": 1.0},
        {"orgUnit": "B", "period": "202501", "dataElement": "var1", "value": 2.0},
        {"orgUnit": "A", "period": "202501", "dataElement": "var2", "value": 3.0},
        {"orgUnit": "B", "period": "202501", "dataElement": "var2", "value": 4.0},
    ]


@pytest.mark.parametrize("bad_value", [None, float("nan"), "not a number"])
def test_format_df_drops_missing_and_non_numeric(bad_value):
    wide = pd.DataFrame({
        "orgUnit": ["A", "B"],
        "period": ["202501", "202501"],
        "var": pd.Series([1.5, bad_value], dtype=object),
    })

    output = _format_df(wide)

    assert output["orgUnit"].tolist() == ["A"]
    assert output["value"].tolist() == [1.5]


def test_format_df_converts_numeric_strings():
    wide = pd.DataFrame({"orgUnit": ["A"], "period": ["202501"], "var": ["2.5"]})

    assert _format_df(wide)["value"].tolist() == [2.5]


def test_format_df_rounds_to_four_decimals():
    wide = pd.DataFrame({
        "orgUnit": ["A", "B"],
        "period": ["202501", "202501"],
        "var": [0.123456, -0.00004],
    })

    assert _format_df(wide)["value"].tolist() == [0.1235, 0.0]


def test_format_df_period_becomes_string():
    wide = pd.DataFrame({"orgUnit": ["A"], "period": [202501], "var": [1.0]})

    assert _format_df(wide)["period"].tolist() == ["202501"]
