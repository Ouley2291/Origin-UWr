import numpy as np
import pytest
from PySide6.QtCore import QSettings

from origin_uwr.core import Dataset, column_index, column_letter
from origin_uwr.ui import MainWindow


@pytest.fixture
def window(qapp, tmp_path):
    window = MainWindow()
    window.theme_library.settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    rows = [["1.0", "2.50", "note"], ["2", "4", "7"], ["3", "6.5", "8"]]
    window.table.show_dataset(Dataset(["x", "y", "z"], rows))
    window.refresh_columns()
    window.show()
    window.control_panel.plot_button.click()
    window.plot_area.code_button.click()
    yield window
    window.mark_saved()
    window.close()


def panel(window):
    return window.plot_tabs.current_panel()


def dialog(window):
    return panel(window).code_dialog


def run(window, old, new):
    editor = dialog(window).editor
    text = editor.toPlainText()
    assert old in text
    editor.set_code(text.replace(old, new))
    dialog(window).run_button.click()


def edit_cell(window, row, column, text):
    table = window.table
    table.apply_changes([(row, column, table.cell_text(row, column), text)], "Edit")


def texts(window, column, count=4):
    return window.table.column_texts(column)[:count]


def test_rows_are_numbered_from_zero(window):
    assert window.table.verticalHeaderItem(0).text() == "0"


def test_column_index_reverses_letter():
    assert [column_index(column_letter(i)) for i in range(800)] == list(range(800))


def test_code_starts_with_columns(window):
    lines = dialog(window).editor.toPlainText().splitlines()
    assert lines[:2] == [
        "A = np.array([1.0, 2.0, 3.0])",
        "B = np.array([2.5, 4.0, 6.5])",
    ]


def test_running_code_changes_only_edited_cells(window):
    run(window, "[1.0, 2.0, 3.0]", "[1, 2.25, 3]")
    assert texts(window, 0) == ["1.0", "2.25", "3", ""]
    assert texts(window, 1) == ["2.50", "4", "6.5", ""]
    assert not panel(window).has_custom_code

    window.table.undo_stack.undo()
    assert texts(window, 0) == ["1.0", "2", "3", ""]
    assert "A = np.array([1.0, 2.0, 3.0])" in dialog(window).editor.toPlainText()


def test_calculations_below_do_not_change_table(window):
    run(window, "ax.set_xlabel", "A = A * 2\nax.set_xlabel")
    dialog(window).run_button.click()
    assert texts(window, 0) == ["1.0", "2", "3", ""]


def test_broken_code_does_not_touch_table(window):
    run(window, "B = np.array([2.5, 4.0, 6.5])", "B = np.array([9, 9, 9])\nboom")
    assert texts(window, 1) == ["2.50", "4", "6.5", ""]


def test_columns_can_grow_and_shrink(window):
    run(window, "np.array([1.0, 2.0, 3.0])", "np.arange(150)")
    assert window.table.rowCount() == 150
    assert window.table.cell_text(149, 0) == "149"
    assert window.table.verticalHeaderItem(149).text() == "149"

    window.table.undo_stack.undo()
    assert window.table.rowCount() == 100

    run(window, "A = np.array([1.0, 2.0, 3.0])", "A = [1.0]")
    assert texts(window, 0) == ["1.0", "", "", ""]
    assert len(panel(window).canvas.axes.lines[0].get_xdata()) == 1


def test_table_edit_updates_plot_and_keeps_custom_code(window):
    run(window, "ax.set_title('y vs x')", "ax.set_title('Mine')")
    dialog(window).editor.set_code(dialog(window).editor.toPlainText() + "# wip")

    edit_cell(window, 0, 1, "10")

    axes = panel(window).canvas.axes
    np.testing.assert_array_equal(axes.lines[0].get_ydata(), [10, 4, 6.5])
    assert axes.get_title() == "Mine"
    text = dialog(window).editor.toPlainText()
    assert "B = np.array([10.0, 4.0, 6.5])" in text
    assert text.endswith("# wip")


def test_table_edit_updates_unfinished_code(window):
    editor = dialog(window).editor
    editor.set_code(editor.toPlainText() + "ax.plot(")
    edit_cell(window, 0, 1, "10")
    assert "B = np.array([10.0, 4.0, 6.5])" in editor.toPlainText()
    assert editor.toPlainText().endswith("ax.plot(")


def test_using_another_column_links_it_and_keeps_text_cells(window):
    run(window, "ax.set_title", "ax.plot(A, C)\nax.set_title")
    assert "C = np.array([np.nan, 7.0, 8.0])" in dialog(window).editor.toPlainText()

    run(window, "[np.nan, 7.0, 8.0]", "[np.nan, 7.0, 9.0]")
    assert texts(window, 2) == ["note", "7", "9", ""]


def test_decimal_comma_is_kept(window):
    edit_cell(window, 0, 1, "2,5")
    run(window, "[2.5, 4.0, 6.5]", "[2.5, 4.75, 6.5]")
    assert texts(window, 1) == ["2,5", "4,75", "6.5", ""]


def test_every_plot_of_the_table_is_updated(window):
    window.plot_area.add_button.click()
    window.control_panel.plot_button.click()
    window.plot_tabs.setCurrentIndex(0)

    run(window, "[2.5, 4.0, 6.5]", "[5, 4.0, 6.5]")

    other = window.plot_tabs.widget(1).canvas
    assert other.axes.lines[0].get_ydata()[0] == 5


def test_fit_is_marked_outdated_until_data_returns(window):
    edit_cell(window, 3, 0, "4")
    edit_cell(window, 3, 1, "8")
    window.control_panel.fit_panel.fit_button.click()
    label = window.control_panel.fit_panel.outdated_label
    assert label.isHidden()

    edit_cell(window, 0, 1, "10")
    assert not label.isHidden()

    window.table.undo_stack.undo()
    assert label.isHidden()


def add_line(window, line):
    run(window, "ax.set_title", f"{line}\nax.set_title")


def header(window, column):
    return window.table.horizontalHeaderItem(column).text()


def test_new_column_from_code(window):
    add_line(window, "D = A * B")

    assert texts(window, 3) == ["2.5", "8", "19.5", ""]
    assert header(window, 3) == "D\n= A * B"
    assert "D = A * B\n\nif theme" in dialog(window).editor.toPlainText()
    assert "Saved to the table: D" in dialog(window).status_label.text()
    assert not panel(window).has_custom_code

    window.table.undo_stack.undo()
    assert texts(window, 3) == ["", "", "", ""]
    assert header(window, 3) == "D"

    window.table.undo_stack.redo()
    assert texts(window, 3) == ["2.5", "8", "19.5", ""]


def test_formula_follows_data_and_one_undo_restores_both(window):
    window.table.set_formula("D", "A * B")
    window.table.set_formula("E", "E = D + 1")

    edit_cell(window, 0, 0, "10")
    assert texts(window, 3)[0] == "25"
    assert texts(window, 4)[0] == "26"

    window.table.undo_stack.undo()
    assert texts(window, 0)[0] == "1.0"
    assert texts(window, 3)[0] == "2.5"
    assert texts(window, 4)[0] == "3.5"


def test_editing_input_and_formula_in_one_run(window):
    editor = dialog(window).editor
    code = editor.toPlainText().replace("[1.0, 2.0, 3.0]", "[10, 2.0, 3.0]")
    editor.set_code(code + "D = A * 2\n")
    dialog(window).run_button.click()

    assert texts(window, 3) == ["20", "4", "6", ""]
    window.table.undo_stack.undo()
    assert texts(window, 3) == ["", "", "", ""]
    assert texts(window, 0)[0] == "1.0"


def test_plotting_calculated_column_keeps_formula(window):
    window.table.set_formula("D", "A * B")
    window.control_panel.y_combo.setCurrentIndex(3)
    window.control_panel.plot_button.click()

    text = dialog(window).editor.toPlainText()
    assert "D = A * B" in text
    assert "y = D[valid]" in text

    edit_cell(window, 0, 1, "100")
    assert panel(window).canvas.axes.lines[0].get_ydata()[0] == 100


def test_editing_calculated_cell_removes_formula(window):
    window.table.set_formula("D", "A * 2")
    edit_cell(window, 1, 3, "99")
    assert texts(window, 3) == ["2", "99", "6", ""]
    assert header(window, 3) == "D"

    window.table.undo_stack.undo()
    assert texts(window, 3) == ["2", "4", "6", ""]
    assert header(window, 3) == "D\n= A * 2"


def test_array_in_code_replaces_formula(window):
    add_line(window, "D = A * 2")
    run(window, "D = A * 2", "D = np.array([7, 8, 9])")
    assert texts(window, 3) == ["7", "8", "9", ""]
    assert window.table.formulas == {}


def test_deleting_formula_line_only_hides_it_in_code(window):
    add_line(window, "D = A * 2")
    run(window, "D = A * 2\n", "")
    assert "D =" not in dialog(window).editor.toPlainText()
    assert window.table.formulas == {"D": "A * 2"}


def test_code_with_other_variables_stays_in_plot(window):
    add_line(window, "T = 300\nD = A * T\nax.plot(A, D)")
    assert texts(window, 3) == ["", "", "", ""]
    assert "Only in this plot: D" in dialog(window).status_label.text()
    assert "T" not in dialog(window).status_label.text().split(":")[1].split("(")[0]


def test_cycle_in_code_is_reported(window):
    window.table.set_formula("D", "A * 2")
    run(window, "A = np.array([1.0, 2.0, 3.0])\n", "A = D + 1\n")
    assert "itself" in dialog(window).status_label.text()
    assert texts(window, 0) == ["1.0", "2", "3", ""]


def test_formula_replaces_old_content_and_undo_restores_it(window):
    window.table.set_formula("C", "A / 2")
    assert texts(window, 2) == ["0.5", "1", "1.5", ""]
    window.table.undo_stack.undo()
    assert texts(window, 2) == ["note", "7", "8", ""]


def test_removing_formula_keeps_values(window):
    window.table.set_formula("D", "A * 2")
    window.table.set_formula("D", "")
    assert texts(window, 3) == ["2", "4", "6", ""]
    edit_cell(window, 0, 0, "50")
    assert texts(window, 3) == ["2", "4", "6", ""]


def test_linking_another_column_does_not_outdate_fit(window):
    edit_cell(window, 3, 0, "4")
    edit_cell(window, 3, 1, "8")
    window.control_panel.fit_panel.fit_button.click()
    edit_cell(window, 5, 2, "1")
    add_line(window, "ax.plot(A, C)")
    assert window.control_panel.fit_panel.outdated_label.isHidden()


def test_column_dialog_sets_name_and_formula(window):
    dialog = window.table.create_column_dialog(3)
    dialog.name_edit.setText(" P  [W] ")
    dialog.formula_edit.setText("A *")
    dialog.accept()
    assert "not a valid formula" in dialog.error_label.text()
    assert dialog.result() == 0
    assert header(window, 3) == "D"

    dialog.formula_edit.setText("A * 3")
    dialog.accept()
    assert dialog.result() == 1
    assert header(window, 3) == "D\nP [W]\n= A * 3"
    assert texts(window, 3) == ["3", "6", "9", ""]


def test_renaming_updates_lists_plots_and_open_code(window):
    controls = window.control_panel
    controls.x_combo.setCurrentIndex(2)
    editor = dialog(window).editor
    editor.set_code(editor.toPlainText() + "# wip")

    window.table.rename_column(0, "U [V]")
    assert header(window, 0) == "A\nU [V]"
    assert controls.x_combo.itemText(0) == "U [V]"
    assert controls.x_combo.currentIndex() == 2
    assert controls.y_error_input.column_combo.itemText(0) == "U [V]"
    axes = panel(window).canvas.axes
    assert axes.get_xlabel() == "U [V]"
    assert axes.get_title() == "y vs U [V]"
    assert "ax.set_xlabel('U [V]')" in editor.toPlainText()
    assert editor.toPlainText().endswith("# wip")
    assert not panel(window).canvas.has_custom_code

    window.table.undo_stack.undo()
    assert panel(window).canvas.axes.get_title() == "y vs x"
    assert controls.x_combo.itemText(0) == "x"


def test_renaming_keeps_own_plot_title(window):
    run(window, "ax.set_title('y vs x')", "ax.set_title('Mine')")
    window.table.rename_column(1, "I [mA]")
    axes = panel(window).canvas.axes
    assert axes.get_title() == "Mine"
    assert axes.get_ylabel() == "I [mA]"


def test_empty_name_goes_back_to_letter(window):
    window.table.rename_column(0, "")
    assert header(window, 0) == "A"
    assert panel(window).canvas.axes.get_xlabel() == "A"
    window.table.rename_column(40, "far")
    assert window.table.column_names()[40] == "far"


def test_new_table_forgets_formulas(window, monkeypatch):
    monkeypatch.setattr(window, "confirm_discard_changes", lambda: True)
    window.table.set_formula("D", "A * 2")
    window.new_table()
    assert window.table.formulas == {}
    assert header(window, 3) == "D"


def test_libraries_in_plot_code(window, tmp_path):
    add_line(window, "D = scipy.special.erf(A) * math.pi")
    assert window.table.formulas == {"D": "scipy.special.erf(A) * math.pi"}
    script = panel(window).canvas.script(dialog(window).editor.toPlainText())
    assert script.startswith("import math\nimport scipy\n")


def test_unfinished_code_can_be_saved_as_script(window):
    assert "ax.plot(" in panel(window).canvas.script("ax.plot(")
