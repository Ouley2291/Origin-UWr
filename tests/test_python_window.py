import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from origin_uwr.core import Dataset, Uncertainty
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
    window.python_window.load_script("")
    window.menu_bar.python_action.trigger()
    yield window
    window.python_window.editor.clear()
    window.mark_saved()
    window.close()


def run(window, code):
    python = window.python_window
    python.editor.set_code(python.project_text + code)
    python.run_button.click()
    lines = python.output.toPlainText().splitlines()
    return "\n".join(line for line in lines if not line.startswith("["))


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
    assert status(window).startswith("Line 6: NameError")
    assert "[error] Line 6" in window.python_window.output.toPlainText()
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
    assert status(window).startswith("Line 4")


def code(window):
    return window.python_window.editor.toPlainText()


def test_code_starts_with_project_data_and_follows_table(window):
    python = window.python_window
    assert code(window) == (
        "A = np.array([1.0, 2.0, 3.0, 4.0])\nB = np.array([3.0, 5.0, 7.0, 9.0])\n\n"
    )
    python.editor.set_code(code(window) + "print(A.sum())  # mine")

    window.table.enter_text(0, 0, "10")
    window.table.enter_text(0, 2, "A[0] * 2")
    window.table.set_formula("D", "A * B")
    assert code(window) == (
        "A = np.array([10.0, 2.0, 3.0, 4.0])\nB = np.array([3.0, 5.0, 7.0, 9.0])\n"
        "C = np.array([20.0])\nD = A * B\nC[0] = A[0] * 2\n\nprint(A.sum())  # mine"
    )
    python.run_button.click()
    assert python.output.toPlainText() == "19.0"
    assert window.table.formulas == {"C[0]": "A[0] * 2", "D": "A * B"}


def test_hidden_window_catches_up_when_shown(window):
    window.python_window.hide()
    window.table.enter_text(0, 0, "10")
    window.menu_bar.python_action.trigger()
    assert "A = np.array([10.0" in code(window)


def test_editing_project_data_updates_table_and_keeps_formulas(window):
    window.table.set_formula("C", "A * B")
    editor = window.python_window.editor
    editor.set_code(code(window).replace("[1.0, 2.0", "[5, 2.0") + "A[1] = 0")
    window.python_window.run_button.click()
    assert texts(window, 0) == ["5", "0", "3", "4"]
    assert texts(window, 2) == ["15", "0", "21", "36"]
    assert window.table.formulas == {"C": "A * B"}
    assert code(window).startswith("A = np.array([5.0, 0.0, 3.0, 4.0])")
    assert code(window).endswith("\n\nA[1] = 0")

    window.table.undo_stack.undo()
    assert texts(window, 0) == ["1", "2", "3", "4"]


def test_editing_formula_line_changes_formula(window):
    window.table.set_formula("C", "A * B")
    editor = window.python_window.editor
    editor.set_code(code(window).replace("A * B", "A + B"))
    window.python_window.run_button.click()
    assert window.table.formulas == {"C": "A + B"}
    assert texts(window, 2) == ["4", "7", "10", "13"]


def test_first_lines_become_formulas_also_below_imports(window):
    run(window, "import json\nC = A * B\nprint(C[0])\nD = A * 2")
    assert window.table.formulas == {"C": "A * B"}
    assert texts(window, 3) == ["2", "4", "6", "8"]
    assert "C = A * B\n\nimport json" in code(window)


def test_output_lists_changes(window):
    run(window, "A[0] = 5")
    output = window.python_window.output
    assert output.toPlainText() == "[table] A = [5. 2. 3. 4.]"
    run(window, "x = 1")
    assert "Nothing was printed" in output.toPlainText()


def test_error_after_plot_restores_table(window):
    run(window, "A[0] = 5\nplot(A, B)\nboom")
    assert texts(window, 0)[0] == "1"
    assert window.table.undo_stack.isClean()
    assert not window.table.undo_stack.canRedo()
    assert code(window).endswith("boom")


def test_every_project_has_its_own_code(window, tmp_path, monkeypatch):
    run(window, "print('first')")
    window.write_to(str(tmp_path / "first.uwr"))

    window.new_table()
    assert code(window) == ""
    run(window, "A[0] = 1")
    window.write_to(str(tmp_path / "second.uwr"))

    for name, ending in (("first", "print('first')"), ("second", "A[0] = 1")):
        path = str(tmp_path / f"{name}.uwr")
        monkeypatch.setattr(
            QFileDialog, "getOpenFileName", lambda *args, path=path: (path, "")
        )
        window.open_file()
        assert code(window).startswith("A = np.array([1.0")
        assert code(window).endswith(ending)


def test_unsaved_script_is_not_lost_silently(window, monkeypatch):
    questions = []

    def ask(*args):
        questions.append(args)
        return QMessageBox.StandardButton.Cancel

    monkeypatch.setattr(QMessageBox, "question", ask)
    run(window, "print(1)")
    window.new_table()
    assert len(questions) == 1
    assert code(window).endswith("print(1)")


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


def body(window):
    return window.python_window.script


def test_plot_button_names_tab_and_writes_code(window):
    controls = window.control_panel
    controls.plot_button.click()
    assert tabs(window) == ["B vs A"]
    assert body(window) == "plot(A, B, style='Line')\n"

    controls.style_combo.setCurrentText("Scatter")
    controls.y_error_input.set_uncertainty(Uncertainty.constant(0.5))
    controls.fit_panel.fit_button.click()
    line = "fit(A, B, 'Linear', style='Scatter', y_error=0.5)\n"
    assert body(window) == line

    window.plot_area.add_button.click()
    controls.plot_button.click()
    assert tabs(window) == ["B vs A", "B vs A (2)"]
    second = "plot(A, B, style='Scatter', y_error=0.5, title='B vs A (2)')\n"
    assert body(window) == line + second

    window.python_window.run_button.click()
    assert status(window) == "Done"
    assert tabs(window) == ["B vs A", "B vs A (2)"]

    window.plot_tabs.close_plot(0)
    assert body(window) == second


def test_own_title_is_kept_and_written(window, monkeypatch):
    window.control_panel.plot_button.click()
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("Ohm", True))
    window.plot_tabs.rename_plot(0)
    assert body(window) == "plot(A, B, style='Line', title='Ohm')\n"

    window.control_panel.x_combo.setCurrentIndex(1)
    window.control_panel.plot_button.click()
    assert tabs(window) == ["Ohm"]
    assert body(window) == "plot(B, B, style='Line', title='Ohm')\n"


def test_run_keeps_edited_plot_without_asking(window, monkeypatch):
    window.control_panel.plot_button.click()
    canvas = window.plot_tabs.current_panel().canvas
    canvas.apply_code(canvas.code + "ax.set_title('Mine')\n")
    monkeypatch.setattr(QMessageBox, "question", lambda *args: pytest.fail("asked"))
    window.python_window.run_button.click()
    assert canvas.axes.get_title() == "Mine"


def test_declined_replacement_does_not_change_code(window, monkeypatch):
    window.control_panel.plot_button.click()
    canvas = window.plot_tabs.current_panel().canvas
    canvas.apply_code(canvas.code + "ax.set_title('Mine')\n")
    answer = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answer)
    window.control_panel.style_combo.setCurrentText("Scatter")
    window.control_panel.plot_button.click()
    assert body(window) == "plot(A, B, style='Line')\n"


def test_formula_below_plot_line_is_live(window):
    window.control_panel.plot_button.click()
    editor = window.python_window.editor
    editor.set_code(code(window) + "C = A * B\nplot(A, C)")
    window.python_window.run_button.click()
    assert status(window) == "Done"
    assert window.table.formulas == {"C": "A * B"}
    assert tabs(window) == ["B vs A", "C vs A"]


def test_script_renames_columns(window):
    run(window, "x = 1\nC = A * B\nrename(C, 'P [W]')\nplot(A, C)")
    assert status(window) == "Done"
    assert "[name] C: P [W]" in window.python_window.output.toPlainText()
    assert window.plot_tabs.current_panel().canvas.axes.get_ylabel() == "P [W]"
    window.table.undo_stack.undo()
    assert window.table.column_names()[2] == "C"
