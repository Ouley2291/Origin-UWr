import pytest
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox, QStyleOptionViewItem

from origin_uwr.core import Dataset
from origin_uwr.ui import MainWindow


@pytest.fixture
def window(qapp, tmp_path):
    window = MainWindow()
    window.theme_library.settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    rows = [["1", "10", "note"], ["2", "20", ""], ["3", "30", ""]]
    window.table.show_dataset(Dataset(["x", "y"], rows))
    window.refresh_columns()
    window.show()
    yield window
    window.table.undo_stack.setClean()
    window.close()


def enter(window, row, column, text):
    window.table.setCurrentCell(row, column)
    edit = window.formula_bar.edit
    edit.selectAll()
    QTest.keyClicks(edit, text)
    QTest.keyClick(edit, Qt.Key.Key_Return)


def cell(window, row, column):
    return window.table.cell_text(row, column)


def test_bar_shows_current_cell(window):
    assert window.formula_bar.name_label.text() == "A[0]"
    window.table.setCurrentCell(2, 1)
    assert window.formula_bar.name_label.text() == "B[2]"
    assert window.formula_bar.edit.text() == "30"


def test_product_of_two_cells_is_live(window):
    enter(window, 0, 3, "= A[1] * B[2]")
    assert cell(window, 0, 3) == "60"
    assert window.formula_bar.edit.text() == "= A[1] * B[2]"

    enter(window, 1, 0, "5")
    assert cell(window, 0, 3) == "150"

    window.table.undo_stack.undo()
    assert cell(window, 0, 3) == "60"
    window.table.undo_stack.undo()
    assert cell(window, 0, 3) == ""
    window.table.undo_stack.redo()
    assert cell(window, 0, 3) == "60"


def test_assignment_changes_another_cell(window):
    enter(window, 0, 0, "B[1] = 7")
    assert cell(window, 1, 1) == "7"
    assert cell(window, 0, 0) == "1"
    assert window.table.formulas == {}

    enter(window, 0, 0, "B[1] = A[2] + 1")
    assert window.table.formulas == {"B[1]": "A[2] + 1"}
    assert cell(window, 1, 1) == "4"


def test_column_formula_from_bar(window):
    enter(window, 0, 3, "D = A * B")
    assert [cell(window, row, 3) for row in range(3)] == ["10", "40", "90"]
    assert window.formula_bar.edit.text() == "D = A * B"


def test_value_replaces_formula_even_when_equal(window):
    enter(window, 0, 3, "= A[0] * 60")
    enter(window, 0, 3, "60")
    assert window.table.formulas == {}
    window.table.undo_stack.undo()
    assert window.table.formulas == {"D[0]": "A[0] * 60"}


def test_formula_over_text_is_undone(window):
    enter(window, 0, 2, "= A[0] + 1")
    assert cell(window, 0, 2) == "2"
    window.table.undo_stack.undo()
    assert cell(window, 0, 2) == "note"


def test_cell_formula_inside_calculated_column_keeps_other_values(window):
    enter(window, 0, 3, "D = A * 2")
    enter(window, 1, 3, "= A[0] + 100")
    assert [cell(window, row, 3) for row in range(3)] == ["2", "101", "6"]
    assert window.table.formulas == {"D[1]": "A[0] + 100"}
    window.table.undo_stack.undo()
    assert [cell(window, row, 3) for row in range(3)] == ["2", "4", "6"]


def test_delete_removes_formula(window):
    enter(window, 0, 3, "= A[50]")
    assert cell(window, 0, 3) == ""
    window.table.setCurrentCell(0, 3)
    window.table.delete_selection()
    assert window.table.formulas == {}


def test_wrong_formula_keeps_typed_text(window, monkeypatch):
    messages = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: messages.append(args[2]))
    enter(window, 0, 3, "= A * B")
    assert "single number" in messages[0]
    assert window.formula_bar.edit.text() == "= A * B"
    assert window.table.formulas == {}


def test_clicking_cell_inserts_it(window):
    window.table.setCurrentCell(0, 3)
    edit = window.formula_bar.edit
    QTest.keyClicks(edit, "= ")
    for row, column in ((1, 0), (2, 1)):
        center = window.table.visualRect(window.table.model().index(row, column))
        QTest.mouseClick(
            window.table.viewport(),
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            center.center(),
        )
        if row == 1:
            QTest.keyClicks(edit, " * ")
    assert edit.text() == "= A[1] * B[2]"
    QTest.keyClick(edit, Qt.Key.Key_Return)
    assert cell(window, 0, 3) == "60"


def test_escape_restores_cell(window):
    edit = window.formula_bar.edit
    QTest.keyClicks(edit, "junk")
    QTest.keyClick(edit, Qt.Key.Key_Escape)
    assert edit.text() == "1"


def test_formula_typed_in_cell(window):
    table = window.table
    index = table.model().index(0, 3)
    editor = table.itemDelegate().createEditor(
        table.viewport(), QStyleOptionViewItem(), index
    )
    editor.setText("=A[0]+B[0]")
    table.itemDelegate().setModelData(editor, table.model(), index)
    assert cell(window, 0, 3) == "11"
    table.itemDelegate().setEditorData(editor, index)
    assert editor.text() == "= A[0] + B[0]"


def test_code_without_equals_sign_is_calculated(window):
    enter(window, 0, 3, "5*8")
    enter(window, 1, 3, "math.sqrt(4)")
    assert [cell(window, row, 3) for row in range(2)] == ["40", "2"]
    window.table.setCurrentCell(1, 3)
    assert window.formula_bar.edit.text() == "= math.sqrt(4)"


def test_enter_calculates_code_already_stored_as_text(window):
    window.table.apply_changes([(0, 3, "", "5*8")], "Edit")
    window.table.setCurrentCell(0, 3)
    QTest.keyClick(window.formula_bar.edit, Qt.Key.Key_Return)
    assert cell(window, 0, 3) == "40"


def test_quoted_text_is_not_calculated(window):
    enter(window, 0, 3, "= '10-12'")
    assert cell(window, 0, 3) == "10-12"
