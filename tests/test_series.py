# ruff: noqa: F811
import json

import pytest
from PySide6.QtWidgets import QMessageBox

from origin_uwr.core import Uncertainty, plot_call, project_to_json, replace_plot_call
from origin_uwr.ui.propagation_dialog import PropagationDialog

from .test_python_window import body, run, status, tabs, texts, window  # noqa: F401


def axes(window):
    return window.plot_tabs.current_panel().canvas.axes


def labels(window):
    return [text.get_text() for text in axes(window).get_legend().get_texts()]


def add_columns(window):
    window.table.set_formula("C", "A * 10")
    window.table.set_formula("D", "A ** 2")
    window.table.rename_column(2, "ten")


def choose(window, column):
    window.control_panel.y_combo.setCurrentIndex(column)


def test_series_are_added_fitted_and_written_to_code(window):
    add_columns(window)
    controls = window.control_panel
    controls.style_combo.setCurrentText("Scatter")
    controls.add_button.click()
    choose(window, 2)
    controls.add_button.click()
    assert controls.y_combo.currentIndex() == 2
    assert tabs(window) == ["B, C vs A"]
    assert body(window) == "plot(A, [B, C], style='Scatter')\n"
    assert labels(window) == ["y", "ten"]
    assert len(axes(window).lines) == 2

    controls.fit_panel.fit_button.click()
    assert labels(window) == ["y", "ten", "Linear"]
    result = window.plot_tabs.current_panel().fit_result
    assert result.parameters[0] == pytest.approx(10)
    assert body(window) == "fit(A, [B, C], 'Linear', style='Scatter', series=1)\n"

    choose(window, 3)
    controls.add_button.click()
    assert window.plot_tabs.current_panel().fit_result.parameters[0] == pytest.approx(10)
    assert tabs(window) == ["B, C, D vs A"]
    window.table.enter_text(0, 1, "50")
    assert not window.plot_tabs.current_panel().is_fit_outdated
    window.table.enter_text(0, 0, "5")
    assert window.plot_tabs.current_panel().is_fit_outdated


def test_renaming_updates_legend(window):
    add_columns(window)
    run(window, "plot(A, [B, C])")
    window.table.rename_column(2, "U")
    assert labels(window) == ["y", "U"]
    assert axes(window).get_ylabel() == "y, U"


def test_script_options_round_trip(window):
    add_columns(window)
    code = (
        "fit(A, [B, D], 'a * x**2 + b', style=['Line', 'Scatter'], y_error=[None, 0.5],"
        " title='Mine', series=1, x_range=(1.0, None), residuals=True)"
    )
    run(window, code)
    assert status(window) == "Done"
    panel = window.plot_tabs.current_panel()
    assert window.plot_code(panel, "Mine") == (
        "fit(A, [B, D], 'a * x ** 2 + b', style=['Line', 'Scatter'],"
        " y_error=[None, 0.5], series=1, x_range=(1.0, None), residuals=True,"
        " title='Mine')"
    )
    fit_panel = window.control_panel.fit_panel
    assert fit_panel.custom_edit.text() == "a * x ** 2 + b"
    assert fit_panel.from_edit.text() == "1"
    assert fit_panel.residuals_check.isChecked()

    before = panel.canvas
    run(window, code)
    assert window.plot_tabs.current_panel().canvas is before


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("plot([A, B], [B, C, A])", "one value for all series"),
        ("fit(A, [B, C], series=2)", "no series 2"),
        ("fit(A, B, x_range=3)", "two values"),
    ],
)
def test_script_errors(window, code, message):
    run(window, code)
    assert message in status(window)


def test_project_keeps_series_and_custom_fit(window, tmp_path):
    add_columns(window)
    run(
        window,
        "fit(A, [B, D], 'a * x**2 + b', y_error=[None, 0.5], series=1,"
        " x_range=(1, 9), residuals=True)",
    )
    settings = window.plot_tabs.current_panel().settings
    before = json.loads(project_to_json(window.current_project()))
    path = str(tmp_path / "a.uwr")
    window.write_to(path)
    window.new_table()
    window.open_path(path)
    assert json.loads(project_to_json(window.current_project())) == before
    assert window.plot_tabs.current_panel().settings == settings
    assert window.control_panel.y_error_input.uncertainty() == Uncertainty.constant(0.5)


def test_wrong_range_and_model_are_reported(window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))
    panel = window.control_panel.fit_panel
    panel.from_edit.setText("abc")
    panel.fit_button.click()
    panel.from_edit.clear()
    panel.model_combo.setCurrentText("Custom…")
    panel.fit_button.click()
    assert "'abc' is not a number" in shown[0]
    assert "Write a model" in shown[1]


def test_picking_range_on_plot(window):
    window.control_panel.fit_panel.pick_button.click()
    assert "Plot the data first" in window.statusBar().currentMessage()
    window.control_panel.plot_button.click()
    window.control_panel.fit_panel.pick_button.click()
    canvas = window.plot_tabs.current_panel().canvas
    canvas.range_selector.onselect(1.23456, 3)
    assert window.control_panel.fit_panel.x_range() == (1.235, 3)
    assert canvas.range_selector is None


def test_calls_with_lists():
    assert plot_call(["A", "D"], ["B", "B"], ["Line", "Line"]) == (
        "plot([A, D], [B, B], style='Line')"
    )
    code = "plot(A, [B, C])\n"
    assert replace_plot_call(code, "B, C vs A", "NEW") == "NEW\n"


def test_propagation_dialog_and_script(window):
    table = window.table
    table.set_formula("C", "A * B")
    dialog = PropagationDialog(table)
    assert dialog.target_combo.currentText() == "D"
    dialog.accept()
    assert "at least one" in dialog.error_label.text()
    dialog.inputs["A"].set_uncertainty(Uncertainty.constant(0.1))
    dialog.accept()
    assert table.formulas["D"] == "np.abs(B * 0.1)"
    assert table.column_name(3) == "ΔC"
    table.undo_stack.undo()
    assert "D" not in table.formulas
    assert table.column_name(3) == "D"

    run(window, "propagate(C, 'D', A=0.1)\nplot(A, C, y_error=D)")
    assert status(window) == "Done"
    assert texts(window, 3)[0] == "0.3"
    run(window, "propagate(C, A, B=0.1)")
    assert "use another column" in status(window)
