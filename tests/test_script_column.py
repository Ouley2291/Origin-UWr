import numpy as np
import pytest

from origin_uwr.core import ScriptColumn, ScriptVariables, run_script


def check(column, expected):
    np.testing.assert_array_equal(np.asarray(column), expected)


def test_writing_past_the_end_grows_column():
    column = ScriptColumn([1, 2])
    column[4] = 5
    check(column, [1, 2, np.nan, np.nan, 5])
    column[5:8] = 0
    assert len(column) == 8
    column[8:] = [1, 2]
    assert len(column) == 10
    column[[11, 10]] = [3, 4]
    check(column[10:], [4, 3])


def test_reading_past_the_end_gives_nan():
    column = ScriptColumn([1, 2])
    assert np.isnan(column[7])
    assert column[-1] == 2
    assert list(column) == [1, 2]


def test_columns_of_different_length_are_combined():
    short, long = ScriptColumn([2]), ScriptColumn([1, 2, 3])
    check(short * long, [2, np.nan, np.nan])
    check(long[short > 1], [1])
    check(short[long > 0], [2, np.nan, np.nan])


def test_works_with_numpy_and_python():
    column = ScriptColumn([1, 4, 9])
    check(np.sqrt(column), [1, 2, 3])
    check(2 * column + 1, [3, 9, 19])
    check(np.where(column > 2, column, 0), [0, 4, 9])
    assert column.sum() == sum(column) == np.sum(column) == 14
    assert np.mean(column) == pytest.approx(14 / 3)
    column *= 2
    check(column, [2, 8, 18])
    column[column > 5] = 0
    check(column, [2, 0, 0])
    column[0] += 1
    assert column[0] == 3


def test_slices_do_not_share_data():
    column = ScriptColumn([1, 2, 3])
    part = column[:2]
    part[0] = 9
    assert column[0] == 1


def test_row_limit():
    with pytest.raises(IndexError, match="limit"):
        ScriptColumn([1])[10**12] = 1


def test_only_column_letters_become_columns():
    variables = ScriptVariables()
    run_script(
        "import numpy as np\nC = np.zeros(2)\nC[3] = 1\nx = np.zeros(2)", variables
    )
    check(variables["C"], [0, 0, np.nan, 1])
    assert isinstance(variables["x"], np.ndarray)
