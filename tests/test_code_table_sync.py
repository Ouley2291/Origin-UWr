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
    window.table.undo_stack.setClean()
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


def test_plot_of_previous_table_is_unlinked(window, monkeypatch):
    monkeypatch.setattr(window, "confirm_discard_changes", lambda: True)
    window.new_table()
    edit_cell(window, 0, 0, "50")
    window.plot_tabs.setCurrentIndex(0)

    assert panel(window).canvas.columns["A"][0] == 1
    run(window, "[1.0, 2.0, 3.0]", "[9, 2.0, 3.0]")
    assert panel(window).canvas.axes.lines[0].get_xdata()[0] == 9
    assert texts(window, 0) == ["50", "", "", ""]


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
