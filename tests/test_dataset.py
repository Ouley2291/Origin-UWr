import math

import numpy as np
import pytest

from origin_uwr.core import Dataset, Uncertainty, column_letter, parse_number


@pytest.mark.parametrize(
    ("index", "expected"), [(0, "A"), (25, "Z"), (26, "AA"), (701, "ZZ")]
)
def test_column_letter(index, expected):
    assert column_letter(index) == expected


@pytest.mark.parametrize(
    ("text", "expected"), [("1.5", 1.5), ("1,5", 1.5), (" 2 ", 2.0), ("-3e2", -300.0)]
)
def test_parse_number(text, expected):
    assert parse_number(text) == expected


def test_parse_number_returns_nan_for_text():
    assert math.isnan(parse_number("abc"))
    assert math.isnan(parse_number(""))


def test_column_names_fill_missing_with_letters():
    dataset = Dataset(header=["x", ""], rows=[["1", "2", "3"]])
    assert dataset.column_names() == ["x", "B", "C"]


def test_xy_data_skips_rows_without_numbers():
    dataset = Dataset(
        header=["x", "y"],
        rows=[["1", "10"], ["2", "abc"], ["3,5", "30"], ["", ""]],
    )
    data = dataset.xy_data(0, 1)
    np.testing.assert_array_equal(data.x, [1.0, 3.5])
    np.testing.assert_array_equal(data.y, [10.0, 30.0])
    assert data.y_errors is None
    assert (data.x_label, data.y_label) == ("x", "y")


def test_xy_data_raises_when_no_numbers():
    dataset = Dataset(header=["a", "b"], rows=[["x", "y"]])
    with pytest.raises(ValueError):
        dataset.xy_data(0, 1)


def test_trimmed_removes_empty_rows_and_columns():
    dataset = Dataset(
        header=["x", "y", "C", "D"],
        rows=[["1", "2", "", ""], ["3", "", "", ""], ["", "", "", ""]],
    )

    trimmed = dataset.trimmed()

    assert trimmed.header == ["x", "y"]
    assert trimmed.rows == [["1", "2"], ["3", ""]]


def test_trimmed_keeps_named_empty_column():
    dataset = Dataset(header=["x", "notes"], rows=[["1", ""]])

    assert dataset.trimmed().header == ["x", "notes"]


def test_column_title_ignores_letter_names():
    dataset = Dataset(header=["time", "B", ""], rows=[["1", "2", "3"]])

    assert [dataset.column_title(i) for i in range(3)] == ["time", "", ""]
    assert dataset.column_names() == ["time", "B", "C"]


def test_trimmed_saves_unnamed_columns_with_empty_header():
    dataset = Dataset(header=["x", "", ""], rows=[["1", "", "5"]])

    assert dataset.trimmed().header == ["x", "", ""]


def test_xy_data_with_errors_skips_rows_without_error():
    dataset = Dataset(
        header=["x", "y", "dy"],
        rows=[["1", "10", "0,5"], ["2", "20", ""], ["3", "30", "1"]],
    )

    data = dataset.xy_data(0, 1, y_error=Uncertainty.from_column(2))

    np.testing.assert_array_equal(data.x, [1.0, 3.0])
    np.testing.assert_array_equal(data.y_errors, [0.5, 1.0])


def test_xy_data_rejects_non_positive_errors():
    dataset = Dataset(header=["x", "y", "dy"], rows=[["1", "10", "0"]])

    with pytest.raises(ValueError, match="positive"):
        dataset.xy_data(0, 1, y_error=Uncertainty.from_column(2))


def test_constant_uncertainty_applies_to_every_point():
    dataset = Dataset(header=["x", "y"], rows=[["1", "10"], ["2", "20"], ["", ""]])

    data = dataset.xy_data(
        0, 1, x_error=Uncertainty.constant(0.1), y_error=Uncertainty.constant(2.0)
    )

    np.testing.assert_array_equal(data.x_errors, [0.1, 0.1])
    np.testing.assert_array_equal(data.y_errors, [2.0, 2.0])


@pytest.mark.parametrize("value", [0.0, -1.0, math.nan])
def test_constant_uncertainty_must_be_positive_number(value):
    dataset = Dataset(header=["x", "y"], rows=[["1", "10"]])

    with pytest.raises(ValueError, match="X uncertainty"):
        dataset.xy_data(0, 1, x_error=Uncertainty.constant(value))
