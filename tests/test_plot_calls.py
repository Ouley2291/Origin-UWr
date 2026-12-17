import pytest

from origin_uwr.core import plot_call, replace_plot_call


def test_plot_call():
    assert plot_call("A", "B", "Line") == "plot(A, B, style='Line')"
    assert plot_call("A", "B", "Scatter", "Linear", "C", 0.1, "B vs A") == (
        "fit(A, B, 'Linear', style='Scatter', x_error=C, y_error=0.1)"
    )
    assert plot_call("A", "B", "Line", title="Ohm").endswith("title='Ohm')")


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("", "NEW\n"),
        ("x = 1", "x = 1\nNEW\n"),
        ("plot(A, B)\nx = 1", "NEW\nx = 1"),
        ("ż = 'ą'; r = fit('A', y='B')", "ż = 'ą'; r = NEW"),
        ("plot(\n    A,\n    B,\n)\n", "NEW\n"),
        ("plot(A, B, title='Other')\n", "plot(A, B, title='Other')\nNEW\n"),
        ("plot(C, D, title='B vs A')\n", "NEW\n"),
        ("broken(", "broken(\nNEW\n"),
        ("NEW\nbroken(", "NEW\nbroken("),
    ],
)
def test_replace_or_append(code, expected):
    assert replace_plot_call(code, "B vs A", "NEW") == expected


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("x = 1\nplot(A, B)\ny = 2", "x = 1\ny = 2"),
        ("r = fit(A, B)", "r = fit(A, B)"),
        ("plot(A, C)", "plot(A, C)"),
        ("for i in A:\n    plot(A, B)", "for i in A:\n    plot(A, B)"),
    ],
)
def test_remove(code, expected):
    assert replace_plot_call(code, "B vs A", None) == expected
