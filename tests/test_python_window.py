import pytest
from PySide6.QtCore import QSettings

from origin_uwr.core import Dataset
from origin_uwr.ui import MainWindow


@pytest.fixture
def window(qapp, tmp_path):
    window = MainWindow()
    window.theme_library.settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    rows = [["1", "3"], ["2", "5"], ["3", "7"], ["4", "9"]]
    window.table.show_dataset(Dataset(["x", "y"], rows))
    window.refresh_columns()
    window.show()
    window.menu_bar.python_action.trigger()
    yield window
    window.table.undo_stack.setClean()
    window.close()


def run(window, code):
    python = window.python_window
    python.editor.set_code(code)
    python.run_button.click()
    return python.output.toPlainText().strip()


def status(window):
    return window.python_window.status_label.text()


def texts(window, column, count=4):
    return window.table.column_texts(column)[:count]


def tabs(window):
    return [window.plot_tabs.tabText(i) for i in range(window.plot_tabs.count())]


def test_output_and_last_value(window):
    assert run(window, "print('hi')\nA.sum()") == "hi\nnp.float64(10.0)"
    assert status(window) == "Done"
    assert window.table.undo_stack.isClean()


def test_changes_are_saved_as_one_undo_step(window):
    run(window, "A[0] = 5\nC = A * B\nD[1] = 8\nt = 300")
    assert texts(window, 0) == ["5", "2", "3", "4"]
    assert texts(window, 2) == ["15", "10", "21", "36"]
    assert texts(window, 3) == ["", "8", "", ""]

    window.table.undo_stack.undo()
    assert texts(window, 0) == ["1", "2", "3", "4"]
    assert texts(window, 2) == [""] * 4


def test_error_shows_line_and_changes_nothing(window):
    assert run(window, "A[0] = 5\nprint('before')\nboom") == "before"
    assert status(window).startswith("Line 3: NameError")
    assert texts(window, 0)[0] == "1"

    run(window, "x = (")
    assert "SyntaxError" in status(window)


def test_script_plots_and_fits(window):
    code = (
        "C = A * 2\nplot(A, C, style='Line', title='Double')\n"
        "r = fit(A, B, 'Linear', y_error=0.5, title='Line')\n"
        "print(round(float(r.parameters[0]), 6))"
    )
    assert run(window, code) == "2.0"
    assert tabs(window) == ["Double", "Line"]
    assert window.control_panel.y_combo.currentText() == "y"
    assert window.plot_tabs.widget(0).canvas.columns.keys() == {"A", "C"}

    run(window, code)
    assert tabs(window) == ["Double", "Line"]

    window.table.undo_stack.undo()
    assert texts(window, 2) == [""] * 4


def test_script_sets_formulas(window):
    run(window, "formula('C', 'A * B')\nformula('D[0]', 'A[0] + 1')\nplot(A, C)")
    assert status(window) == "Done"
    assert window.table.formulas == {"C": "A * B", "D[0]": "A[0] + 1"}
    assert tabs(window) == ["C vs A"]


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("plot(A, B * 2)", "Plots need table columns"),
        ("plot(A, B, style='Dots')", "Unknown style"),
        ("fit(A, B, 'Magic')", "Unknown model"),
        ("formula('C', 'A +')", "not a valid formula"),
    ],
)
def test_helpful_errors(window, code, message):
    run(window, code)
    assert message in status(window)
    assert status(window).startswith("Line 1")


def test_script_is_remembered(window):
    run(window, "A.max()")
    assert window.theme_library.settings.value("python/script") == "A.max()"


def test_only_changed_values_are_rounded(window):
    precise = "0.1234567890123456"
    window.table.enter_text(0, 0, precise)
    run(window, "A[1] = 0.1 + 0.2")
    assert texts(window, 0) == [precise, "0.3", "3", "4"]


def test_libraries_are_ready_in_scripts(window):
    code = "import json\nprint(math.sqrt(4), scipy.special.factorial(3))\njson.dumps(1)"
    assert run(window, code) == "2.0 6.0\n'1'"


def test_loop_writes_past_the_data(window):
    run(window, "A[0] = 5\nB[1] = A[0] + 1\n\nfor i in range(10):\n    B[i] = i")
    assert status(window) == "Done"
    assert texts(window, 0) == ["5", "2", "3", "4"]
    assert texts(window, 1, 11) == [str(i) for i in range(10)] + [""]


def test_loops_work_in_empty_table_and_functions(window, monkeypatch):
    monkeypatch.setattr(window, "confirm_discard_changes", lambda: True)
    window.new_table()
    code = (
        "def fill(column):\n    for i in range(120):\n        column[i] = i ** 2\n"
        "fill(A)\nC = np.sqrt(A)\nplot(A, C)\nfit(C, A, 'Quadratic').r_squared"
    )
    assert run(window, code) == "np.float64(1.0)"
    assert status(window) == "Done"
    assert window.table.cell_text(119, 0) == "14161"
    assert window.table.cell_text(119, 2) == "119"


def test_shorter_column_has_no_trailing_gaps(window):
    window.table.enter_text(3, 1, "")
    assert run(window, "print(len(A), len(B), B.mean())") == "4 3 5.0"
