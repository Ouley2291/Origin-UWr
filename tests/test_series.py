# ruff: noqa: F811
import json

import pytest
from PySide6.QtWidgets import QMessageBox

from origin_uwr.core import (
    Uncertainty,
    plot_call,
    project_from_json,
    project_to_json,
    replace_plot_call,
)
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


def results(window):
    return window.plot_tabs.current_panel().results


def user_chooses(window, column):
    combo = window.control_panel.y_combo
    combo.setCurrentIndex(column)
    combo.activated.emit(column)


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
    assert labels(window) == ["y", "ten", "ten: Linear"]
    result = results(window)[1]
    assert result.parameters[0] == pytest.approx(10)
    assert body(window) == "fit(A, [B, C], [None, 'Linear'], style='Scatter')\n"

    choose(window, 3)
    controls.add_button.click()
    assert results(window)[1].parameters[0] == pytest.approx(10)
    assert tabs(window) == ["B, C, D vs A"]
    window.table.enter_text(0, 1, "50")
    assert not window.plot_tabs.current_panel().is_fit_outdated
    window.table.enter_text(0, 0, "5")
    assert window.plot_tabs.current_panel().is_fit_outdated


def test_every_series_has_its_own_fit(window):
    add_columns(window)
    controls = window.control_panel
    panel = controls.fit_panel
    panel.residuals_check.setChecked(True)
    panel.fit_button.click()
    choose(window, 2)
    panel.from_edit.setText("2")
    controls.y_error_input.set_uncertainty(Uncertainty.constant(0.5))
    panel.fit_button.click()

    assert tabs(window) == ["B, C vs A"]
    assert sorted(labels(window)) == ["ten", "ten: Linear", "y", "y: Linear"]
    assert list(results(window)) == [0, 1]
    assert results(window)[1].parameters[0] == pytest.approx(10)
    assert body(window) == (
        "fit(A, [B, C], 'Linear', style='Line', y_error=[None, 0.5],"
        " x_range=[None, (2.0, None)], residuals=True)\n"
    )
    text = panel.result_view.toPlainText()
    assert text.index("[y]") < text.index("[ten]")

    user_chooses(window, 1)
    assert panel.x_range() is None
    assert controls.y_error_input.uncertainty() is None
    user_chooses(window, 2)
    assert panel.x_range() == (2, None)
    assert controls.y_error_input.uncertainty() == Uncertainty.constant(0.5)

    user_chooses(window, 3)
    assert panel.x_range() is None
    assert not panel.remove_button.isEnabled()

    window.table.rename_column(2, "U")
    assert sorted(labels(window)) == ["U", "U: Linear", "y", "y: Linear"]
    assert "[U]" in panel.result_view.toPlainText()


def test_uncertainty_column_must_be_chosen(window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))
    add_columns(window)
    controls = window.control_panel
    controls.x_error_input.mode_combo.setCurrentText("Column")
    assert controls.x_error_input.column_combo.currentIndex() == -1
    for button in (
        controls.plot_button,
        controls.add_button,
        controls.fit_panel.fit_button,
        controls.uncertainty_button,
    ):
        button.click()
    assert len(shown) == 4
    assert all("Choose the column with X" in text for text in shown)
    controls.x_error_input.column_combo.setCurrentIndex(0)
    controls.plot_button.click()
    assert "plotted data itself" in shown[-1]
    assert window.plot_tabs.current_panel().is_empty


def test_uncertainties_are_added_edited_and_removed(window):
    add_columns(window)
    controls = window.control_panel
    controls.uncertainty_button.click()
    assert "Choose Column or Value" in window.statusBar().currentMessage()
    run(window, "fit(A, [B, C])")
    assert controls.uncertainty_button.text() == "Add uncertainties"

    user_chooses(window, 2)
    controls.y_error_input.mode_combo.setCurrentText("Value")
    controls.y_error_input.value_edit.setText("0,006")
    controls.uncertainty_button.click()
    assert controls.uncertainty_button.text() == "Update uncertainties"
    assert controls.y_combo.currentIndex() == 2
    assert list(results(window)) == [0, 1]
    assert not results(window)[0].is_weighted
    assert results(window)[1].is_weighted

    controls.y_error_input.value_edit.setText("0.5")
    controls.y_error_input.value_edit.returnPressed.emit()
    series = window.plot_tabs.current_panel().settings.series
    assert series[0].y_error is None
    assert series[1].y_error == Uncertainty.constant(0.5)

    controls.y_error_input.set_uncertainty(None)
    controls.uncertainty_button.click()
    assert not results(window)[1].is_weighted
    assert controls.uncertainty_button.text() == "Add uncertainties"


def test_fit_is_removed_from_one_series(window):
    add_columns(window)
    run(window, "fit(A, [B, C])")
    panel = window.control_panel.fit_panel
    assert list(results(window)) == [0, 1]
    user_chooses(window, 2)
    panel.remove_button.click()
    assert list(results(window)) == [0]
    assert labels(window) == ["y", "ten", "y: Linear"]
    assert not panel.remove_button.isEnabled()
    user_chooses(window, 1)
    panel.remove_button.click()
    assert results(window) == {}
    assert panel.result_view.toPlainText() == ""


def test_script_fits_return_results_and_round_trip(window):
    add_columns(window)
    code = (
        "fit(A, [B, C, D], ['Linear', None, 'Quadratic'],"
        " x_range=[(1.0, None), None, None])"
    )
    run(window, f"r = {code}\nprint(r[0].model.name, r[1], r[2].model.name)")
    assert status(window) == "Done"
    assert "Linear None Quadratic" in window.python_window.output.toPlainText()
    settings = window.plot_tabs.current_panel().settings
    call = window.plot_code(window.plot_tabs.current_panel(), "B, C, D vs A")
    window.plot_tabs.close_plot(0)
    run(window, call)
    assert window.plot_tabs.current_panel().settings == settings


def test_project_with_one_fit_per_plot_still_opens(window):
    add_columns(window)
    run(
        window,
        "fit(A, [B, C], [None, 'Linear'], x_range=(1, None), residuals=True)",
    )
    panel = window.plot_tabs.current_panel()
    data = json.loads(project_to_json(window.current_project()))
    data["version"] = 2
    plot = data["plots"][0]
    plot["fit"] = plot.pop("fits")[0]
    del plot["fit"]["series"]
    for series in plot["settings"]["series"]:
        del series["fit"]
    plot["settings"] |= {"fitted": 1, "x_range": [1, None]}

    window.show_project(project_from_json(json.dumps(data)))
    opened = window.plot_tabs.current_panel()
    assert opened is not panel
    assert opened.settings == panel.settings
    assert list(opened.results) == [1]
    assert window.control_panel.y_combo.currentIndex() == 2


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
        "fit(A, [B, D], [None, 'a * x ** 2 + b'], style=['Line', 'Scatter'],"
        " y_error=[None, 0.5], x_range=(1.0, None), residuals=True,"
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
        ("fit(A, [B, C], ['Linear'])", "for all series or for each one"),
        ("fit(A, [B, C], [None, None])", "at least one series"),
        ("fit(A, [B, A], x_range=[(0, 1), None])", "y: Linear fit needs"),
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
