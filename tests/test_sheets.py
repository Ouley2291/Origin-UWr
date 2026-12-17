import datetime
import json

import pytest
from openpyxl import Workbook
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from origin_uwr.core import (
    Dataset,
    Project,
    Sheet,
    project_from_json,
    project_to_json,
    read_tables,
)
from origin_uwr.ui import MainWindow


@pytest.fixture
def window(qapp, tmp_path):
    window = MainWindow()
    window.theme_library.settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    window.show()
    first = Dataset(["x", "y"], [["1", "3"], ["2", "5"], ["3", "7"]])
    second = Dataset(["t", "v"], [["10", "1"], ["20", "4"], ["30", "9"]])
    window.show_project(
        Project(
            [
                Sheet("First", first, {"C": "A * B"}, "print('one')"),
                Sheet("Second", second, {"C": "A + B"}, "print('two')"),
            ]
        )
    )
    yield window
    window.mark_saved()
    window.close()


@pytest.fixture
def excel_path(tmp_path):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Day 1"
    sheet.append([])
    sheet.append(["t [s]", "U [V]", "note", "date"])
    sheet.append([1, 2.5, "ok", datetime.datetime(2026, 5, 1)])
    sheet.append([2, 3.0, None, None])
    other = workbook.create_sheet("Day 2")
    other.append([1, 2])
    other.append([3, 4])
    path = tmp_path / "lab.xlsx"
    workbook.save(path)
    return str(path)


def select(window, index):
    window.sheets.setCurrentIndex(index)


def script(window):
    return window.python_window.script


def run(window, code):
    python = window.python_window
    python.editor.set_code(python.project_text + code)
    python.run_button.click()


def plot_titles(window):
    return [window.plot_tabs.tabText(i) for i in range(window.plot_tabs.count())]


def test_excel_is_read_with_and_without_header(excel_path):
    tables = read_tables(excel_path)
    assert list(tables) == ["Day 1", "Day 2"]
    assert tables["Day 1"].header == ["t [s]", "U [V]", "note", "date"]
    assert tables["Day 1"].rows == [["1", "2.5", "ok", "2026-05-01"], ["2", "3", "", ""]]
    assert tables["Day 2"].column_title(0) == ""
    assert tables["Day 2"].rows == [["1", "2"], ["3", "4"]]


def test_wrong_excel_file(tmp_path):
    path = tmp_path / "bad.xlsx"
    path.write_text("nothing")
    with pytest.raises(ValueError, match="not a valid Excel"):
        read_tables(path)


def test_open_and_import_excel(window, excel_path, monkeypatch):
    window.open_path(excel_path)
    assert window.sheets.names() == ["Day 1", "Day 2"]
    assert window.table.column_name(0) == "t [s]"
    assert not window.isWindowModified()

    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a: (excel_path, ""))
    window.menu_bar.import_action.trigger()
    assert window.sheets.names() == ["Day 1", "Day 2", "Day 1 (2)", "Day 2 (2)"]
    assert window.isWindowModified()


def test_each_sheet_has_own_formulas_code_and_undo(window):
    assert script(window) == "print('one')"
    assert window.table.cell_text(0, 2) == ""
    window.table.enter_text(0, 0, "4")
    assert window.table.cell_text(0, 2) == "12"

    select(window, 1)
    assert script(window) == "print('two')"
    assert "A = np.array([10.0" in window.python_window.editor.toPlainText()
    assert window.control_panel.x_combo.itemText(0) == "t"
    assert not window.table.undo_stack.canUndo()
    window.table.enter_text(0, 0, "5")
    window.menu_bar.edit_menu.actions()[0].trigger()
    assert window.table.cell_text(0, 0) == "10"

    select(window, 0)
    assert window.table.cell_text(0, 0) == "4"
    window.menu_bar.edit_menu.actions()[0].trigger()
    assert window.table.cell_text(0, 0) == "1"


def test_switching_does_not_mark_project(window):
    select(window, 1)
    select(window, 0)
    assert not window.isWindowModified()


def test_plots_stay_with_their_sheet(window):
    window.control_panel.plot_button.click()
    select(window, 1)
    window.control_panel.plot_button.click()
    assert plot_titles(window) == ["B vs A", "B vs A"]
    assert script(window) == "print('two')\nplot(A, B, style='Line')\n"

    window.table.enter_text(0, 0, "11")
    data = [panel.canvas.axes.lines[0].get_xdata()[0] for panel in window.plot_tabs.panels()]
    assert data == [1, 11]

    window.plot_tabs.setCurrentIndex(0)
    assert window.sheets.currentIndex() == 0
    assert script(window) == "print('one')\nplot(A, B, style='Line')\n"
    window.table.rename_column(1, "U")
    labels = [panel.canvas.axes.get_ylabel() for panel in window.plot_tabs.panels()]
    assert labels == ["U", "v"]

    window.plot_tabs.close_plot(1)
    select(window, 1)
    assert script(window) == "print('two')\n"


def test_plot_code_changes_its_own_sheet(window):
    window.control_panel.plot_button.click()
    canvas = window.plot_tabs.current_panel().canvas
    select(window, 1)
    canvas.apply_code(canvas.code.replace("A = np.array([1.0", "A = np.array([8.0"))
    assert window.table.cell_text(0, 0) == "10"
    select(window, 0)
    assert window.table.cell_text(0, 0) == "8"


def test_series_from_other_sheet_are_refused(window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[2]))
    window.control_panel.plot_button.click()
    select(window, 1)
    window.control_panel.add_button.click()
    assert "same sheet" in shown[0]

    run(window, "D = sheet('First')['y']\nplot(A, [B, D])")
    assert window.python_window.status_label.text() == "Done"
    assert window.table.cell_text(2, 3) == "7"
    assert plot_titles(window) == ["B vs A", "B, D vs A"]
    run(window, "sheet('Nope')")
    assert "First, Second" in window.python_window.status_label.text()


@pytest.mark.parametrize("deleted", [0, 1])
def test_deleting_sheet_closes_its_plots(window, monkeypatch, deleted):
    window.control_panel.plot_button.click()
    window.plot_area.add_button.click()
    window.control_panel.plot_button.click()
    select(window, 1)
    window.control_panel.plot_button.click()

    answer = QMessageBox.StandardButton.No
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answer)
    window.sheets.delete_sheet(deleted)
    assert window.sheets.count() == 2
    answer = QMessageBox.StandardButton.Yes
    window.sheets.delete_sheet(deleted)

    assert window.sheets.names() == [["Second"], ["First"]][deleted]
    assert len(plot_titles(window)) == [1, 2][deleted]
    assert script(window).startswith(["print('two')", "print('one')"][deleted])
    project_to_json(window.current_project())
    window.sheets.delete_sheet(0)
    assert window.sheets.count() == 1


def test_deleting_sheet_with_the_only_plot(window, monkeypatch):
    answer = QMessageBox.StandardButton.Yes
    monkeypatch.setattr(QMessageBox, "question", lambda *args: answer)
    window.control_panel.plot_button.click()
    window.sheets.delete_sheet(0)
    assert plot_titles(window) == ["Plot 1"]
    project_to_json(window.current_project())
    window.control_panel.plot_button.click()
    assert window.plot_tabs.current_panel().canvas.axes.get_xlabel() == "t"


def test_new_sheet_and_rename(window, monkeypatch):
    window.sheets.add_button.click()
    assert window.sheets.names()[-1] == "Sheet1"
    assert window.sheets.currentIndex() == 2
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("First", True))
    window.sheets.rename_sheet(2)
    assert window.sheets.names()[-1] == "First (2)"
    assert window.python_window.windowTitle() == "Python - First (2)"


def test_project_round_trip(window, tmp_path):
    window.control_panel.plot_button.click()
    select(window, 1)
    window.control_panel.fit_panel.fit_button.click()
    before = json.loads(project_to_json(window.current_project()))
    path = str(tmp_path / "two.uwr")
    window.write_to(path)
    window.new_table()
    assert window.sheets.names() == ["Sheet1"]
    window.open_path(path)
    assert json.loads(project_to_json(window.current_project())) == before
    assert not window.isWindowModified()
    assert window.sheets.currentIndex() == 1
    window.plot_tabs.setCurrentIndex(0)
    assert window.sheets.currentIndex() == 0


def test_old_project_files_still_open():
    settings = {
        "x_column": 0,
        "y_column": 1,
        "x_error": None,
        "y_error": {"column": None, "value": 0.5},
        "style": "Line",
    }
    old = {
        "format": "origin-uwr",
        "version": 1,
        "table": {
            "titles": ["x", "y"],
            "rows": [["1", "2"]],
            "delimiter": ";",
            "formulas": {"C": "A * 2"},
        },
        "script": "print(1)",
        "plots": [
            {
                "title": "B vs A",
                "theme": {},
                "settings": settings,
                "body": "",
                "generated_body": "",
                "names": ["A", "B"],
                "plotted_names": ["A", "B"],
                "fit": None,
            }
        ],
        "current_plot": 0,
    }
    project = project_from_json(json.dumps(old))
    assert [sheet.name for sheet in project.sheets] == ["Sheet1"]
    assert project.sheets[0].script == "print(1)"
    assert project.sheets[0].formulas == {"C": "A * 2"}
    assert project.plots[0].sheet == 0
