import numpy as np
import pytest

from origin_uwr.core import (
    FormulaError,
    calculate,
    measured_columns,
    propagation_formula,
)

COLUMNS = {
    "A": np.array([1.2, 2.5, 3.1]),
    "B": np.array([0.4, 0.7, 0.9]),
    "E": np.array([0.01, 0.02, 0.03]),
}


def numeric_error(formula, errors):
    total = 0
    for name, error in errors.items():
        step = 1e-6
        up = {**COLUMNS, name: COLUMNS[name] + step}
        down = {**COLUMNS, name: COLUMNS[name] - step}
        slope = (calculate(formula, up) - calculate(formula, down)) / (2 * step)
        size = COLUMNS[error] if isinstance(error, str) else error
        total = total + (slope * size) ** 2
    return np.sqrt(total)


@pytest.mark.parametrize(
    "formula",
    [
        "A * B",
        "A / B",
        "3 * A - B + 2",
        "-A * (B - 4)",
        "A ** 2 / B ** 0.5",
        "A ** B",
        "2 ** A + B",
        "np.sqrt(A) * np.exp(-B)",
        "np.log(A) + np.log10(B) + np.log2(A)",
        "np.sin(A * B) / np.cos(B) + np.tan(B)",
        "np.arcsin(B) + np.arccos(B) * np.arctan(A)",
        "np.sinh(A) + np.cosh(B) + np.tanh(A)",
        "abs(B - A) + np.abs(A) + np.square(B) + np.power(A, 3)",
        "np.pi * A ** 2 * B * A.size",
    ],
)
def test_matches_numeric_derivative(formula):
    if ".size" in formula:
        with pytest.raises(FormulaError, match="Cannot propagate"):
            propagation_formula("C", {"C": formula}, {"A": 0.1})
        return
    errors = {"A": "E", "B": 0.05}
    result = propagation_formula("C", {"C": formula}, errors)
    np.testing.assert_allclose(
        calculate(result, COLUMNS), numeric_error(formula, errors), rtol=1e-5
    )


def test_formulas_are_readable():
    formulas = {"C": "A * B"}
    assert propagation_formula("C", formulas, {"A": 0.1, "B": "E"}) == (
        "np.sqrt((B * 0.1) ** 2 + (A * E) ** 2)"
    )
    assert propagation_formula("C", formulas, {"A": 0.1}) == "np.abs(B * 0.1)"


def test_shared_inputs_are_not_counted_twice():
    formulas = {"C": "A * B", "D": "C / A"}
    assert measured_columns("D", formulas) == ["A", "B"]
    formula = propagation_formula("D", formulas, {"A": 0.1})
    np.testing.assert_allclose(calculate(formula, COLUMNS), 0, atol=1e-12)


def test_constant_uncertainty_fills_only_rows_with_data():
    formula = propagation_formula("C", {"C": "2 * A"}, {"A": 0.1})
    result = calculate(formula, {"A": np.array([1, np.nan, 3])})
    np.testing.assert_allclose(result, [0.2, np.nan, 0.2])


@pytest.mark.parametrize(
    ("formula", "errors", "message"),
    [
        ("A * B", {}, "at least one"),
        ("A * B", {"D": 1}, "does not depend on D"),
        ("A * B", {"A": -1}, "positive"),
        ("A - A.mean()", {"A": 1}, "Cannot propagate"),
        ("A * A[0]", {"A": 1}, "Cannot propagate"),
        ("np.cumsum(A)", {"A": 1}, "Cannot propagate"),
    ],
)
def test_helpful_errors(formula, errors, message):
    with pytest.raises(FormulaError, match=message):
        propagation_formula("C", {"C": formula}, errors)


def test_column_without_formula():
    with pytest.raises(FormulaError, match="has no formula"):
        propagation_formula("A", {}, {"A": 1})
