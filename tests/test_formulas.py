import numpy as np
import pytest

from origin_uwr.core import (
    FormulaError,
    calculate,
    calculate_all,
    calculate_cell,
    calculate_sheet,
    calculation_order,
    formula_inputs,
    normalize_formula,
    parse_entry,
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


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("=A[0]*B[1]", (None, "A[0] * B[1]")),
        ("A[0] * 2", (None, "A[0] * 2")),
        ("np.pi", (None, "np.pi")),
        ("A[2] = 5", ("A[2]", "5")),
        ("C = A * B", ("C", "A * B")),
        ("5", (None, None)),
        ("-2,5", (None, None)),
        ("note", (None, None)),
        ("A", (None, None)),
        ("T = 300", (None, None)),
        ("T = 300 K", (None, None)),
        ("5*8", (None, "5 * 8")),
        ("-(5*8)", (None, "-(5 * 8)")),
        ("math.sqrt(4)", (None, "math.sqrt(4)")),
        ("scipy.constants.c", (None, "scipy.constants.c")),
        ("sqrt(4)", (None, "sqrt(4)")),
        ("sum(x**2 for x in A)", (None, "sum((x ** 2 for x in A))")),
        ("2024-10-15", (None, None)),
        ("A-12", (None, None)),
        ("f(x)", (None, None)),
        ("data.csv", (None, None)),
        ("1e3", (None, None)),
    ],
)
def test_parse_entry(text, expected):
    assert parse_entry(text) == expected


def sheet(formulas, **columns):
    data = {name: np.array(values, dtype=float) for name, values in columns.items()}
    return calculate_sheet(formulas, data)


def test_cells_and_columns_are_calculated_in_order():
    results = sheet(
        {"C": "B * 2", "B[0]": "A[0] + 1", "B[1]": "B[0] + 1"},
        A=[1, 2],
        B=[0, 0],
        C=[0, 0],
    )
    assert results["B[1]"] == 3
    np.testing.assert_array_equal(results["C"], [4, 6])


def test_sum_below_data_does_not_depend_on_itself():
    assert sheet({"A[3]": "sum(A[0:3])"}, A=[1, 2, 3, 99])["A[3]"] == 6


@pytest.mark.parametrize(
    "formulas", [{"A[0]": "A.mean()"}, {"A[0]": "B[0]", "B[0]": "A[0]"}]
)
def test_cell_cycle_is_rejected(formulas):
    with pytest.raises(FormulaError, match="itself"):
        sheet(formulas, A=[1, 2], B=[1, 2])


def test_long_chain_of_cells():
    count = 3000
    formulas = {f"A[{i}]": f"A[{i - 1}] + 1" for i in range(1, count)}
    assert sheet(formulas, A=[1] + [0] * (count - 1))[f"A[{count - 1}]"] == count


def test_empty_cell_gives_empty_result_and_array_is_an_error():
    assert np.isnan(sheet({"B[0]": "A[7] * 2"}, A=[1] + [np.nan] * 9, B=[0] * 10)["B[0]"])
    assert isinstance(sheet({"B[0]": "A * 2"}, A=[1, 2], B=[0, 0])["B[0]"], FormulaError)


@pytest.mark.parametrize(
    ("formula", "expected"),
    [
        ("5 * 8", 40),
        ("math.sqrt(4)", 2),
        ("statistics.mean([1, 2, 6])", 3),
        ("scipy.special.factorial(5)", 120),
        ("scipy.stats.norm.cdf(0)", 0.5),
        ("sum(x ** 2 for x in A)", 5),
        ("int(math.pi)", 3),
    ],
)
def test_libraries_work_in_cells(formula, expected):
    assert calculate_cell(formula, {"A": np.array([1.0, 2.0])}) == expected


def test_messages_suggest_a_fix():
    with pytest.raises(FormulaError, match="math.sqrt"):
        formula_inputs("sqrt(4)")
    with pytest.raises(FormulaError, match="np.sqrt"):
        calculate("math.sqrt(A)", {"A": np.array([1.0, 2.0])})
