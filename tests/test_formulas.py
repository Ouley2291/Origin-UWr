import numpy as np
import pytest

from origin_uwr.core import (
    FormulaError,
    calculate,
    calculate_all,
    calculation_order,
    formula_inputs,
    normalize_formula,
    with_inputs,
)


def test_normalize_and_inputs():
    assert normalize_formula(" A*B + np.sqrt( AC ) ") == "A * B + np.sqrt(AC)"
    assert formula_inputs("A * B + np.sqrt(AC)") == {"A", "B", "AC"}


@pytest.mark.parametrize("text", ["A *", "C = A", "import os"])
def test_invalid_formula(text):
    with pytest.raises(FormulaError):
        normalize_formula(text)


def test_unknown_name():
    with pytest.raises(FormulaError, match="foo"):
        formula_inputs("A * foo")


def test_calculate_aligns_lengths_and_keeps_gaps():
    result = calculate("A + B", {"A": np.array([1.0, np.nan, 3]), "B": np.ones(4)})
    np.testing.assert_array_equal(result, [2, np.nan, 4, np.nan])


@pytest.mark.parametrize("formula", ["A.mean()", "A.nothing()", "A + Z"])
def test_calculate_rejects(formula):
    with pytest.raises(FormulaError):
        calculate(formula, {"A": np.ones(3)})


def test_chain_is_calculated_in_order():
    formulas = {"B": "C + 1", "C": "A * 2"}
    assert calculation_order(formulas) == ["C", "B"]
    assert with_inputs(["B"], formulas) == ["A", "B", "C"]
    result = calculate_all(formulas, {"A": np.array([1.0])})
    assert result["B"][0] == 3


@pytest.mark.parametrize("formulas", [{"A": "A + 1"}, {"A": "B * 2", "B": "A * 2"}])
def test_cycle_is_rejected(formulas):
    with pytest.raises(FormulaError, match="itself"):
        calculation_order(formulas)


def test_floating_point_noise_is_rounded_away():
    result = calculate("A * B", {"A": np.array([3.0]), "B": np.array([4.4])})
    assert result[0] == 13.2
