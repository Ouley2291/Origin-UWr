import json

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QFileDialog, QMessageBox

from origin_uwr.core import (
    Dataset,
    Project,
    ProjectError,
    Sheet,
    Uncertainty,
    project_from_json,
    project_to_json,
    read_csv,
)
from origin_uwr.ui import MainWindow
from origin_uwr.ui.plot_themes import DARK_THEME


def create_window(settings_path):
    window = MainWindow()
    window.theme_library.settings = QSettings(
        str(settings_path), QSettings.Format.IniFormat
    )
    window.show()
    return window


@pytest.fixture
def window(qapp, tmp_path):
    window = create_window(tmp_path / "settings.ini")
    rows = [[str(i), f"{2 * i + 1},5", ""] for i in range(1, 7)]
    rows[2][2] = "note"
    window.show_project(Project([Sheet(dataset=Dataset(["x", "y", ""], rows, ";"))]), name="data.csv")
    yield window
    window.mark_saved()
    window.close()


@pytest.fixture
def other(qapp, tmp_path):
    window = create_window(tmp_path / "other.ini")
    yield window
    window.mark_saved()
    window.close()


def fill(window):
    controls = window.control_panel
    window.table.set_formula("D", "A * B")
    window.table.enter_text(150, 4, "A[90] + 1")
    controls.y_error_input.set_uncertainty(Uncertainty.constant(0.25))
    controls.fit_panel.fit_button.click()
    window.plot_tabs.setTabText(0, "Fit")

    window.plot_area.add_button.click()
    controls.theme_combo.setCurrentText("Dark")
    controls.y_combo.setCurrentIndex(3)
    controls.plot_button.click()
    canvas = window.plot_tabs.current_panel().canvas
    canvas.apply_code(canvas.code + "ax.set_title('Mine')\n")
    window.python_window.editor.set_code(window.python_window.project_text + "print(1)")


def state(window):
    return json.loads(project_to_json(window.current_project()))


def answer(monkeypatch, button):
    questions = []

    def ask(*args):
        questions.append(args[2])
        return button

    monkeypatch.setattr(QMessageBox, "question", ask)
    return questions


def test_project_round_trip(window, tmp_path):
    fill(window)
    path = str(tmp_path / "my.uwr")
    before = state(window)
    result = window.plot_tabs.widget(0).fits[0].result.summary()

    assert window.write_to(path)
    assert not window.isWindowModified()
    window.new_table()
    assert window.table.formulas == {}
    assert window.open_path(path)

    assert state(window) == before
    assert not window.isWindowModified()
    assert window.windowTitle().startswith("my.uwr")
    assert window.plot_tabs.currentIndex() == 1

    canvas = window.plot_tabs.current_panel().canvas
    assert canvas.axes.get_title() == "Mine"
    assert canvas.plot_theme == DARK_THEME
    assert window.control_panel.theme_combo.currentText() == "Dark"
    assert window.python_window.editor.toPlainText().endswith("print(1)")

    window.plot_tabs.setCurrentIndex(0)
    fit_panel = window.control_panel.fit_panel
    assert fit_panel.result_view.toPlainText() == result
    assert fit_panel.outdated_label.isHidden()
    assert window.control_panel.y_error_input.uncertainty() == Uncertainty.constant(0.25)


def test_opened_project_is_live(window, tmp_path):
    fill(window)
    path = str(tmp_path / "my.uwr")
    window.write_to(path)
    window.open_path(path)

    window.table.enter_text(0, 0, "100")
    assert window.table.cell_text(0, 3) == "350"
    for index in range(2):
        canvas = window.plot_tabs.widget(index).canvas
        assert canvas.axes.lines[0].get_xdata()[0] == 100
    window.plot_tabs.setCurrentIndex(0)
    assert not window.control_panel.fit_panel.outdated_label.isHidden()


def test_custom_theme_is_kept_in_project(window, other, tmp_path, monkeypatch):
    window.theme_library.set_custom(DARK_THEME)
    window.control_panel.select_theme("Custom")
    window.control_panel.plot_button.click()
    path = str(tmp_path / "my.uwr")
    window.write_to(path)

    answer(monkeypatch, QMessageBox.StandardButton.Yes)
    other.open_path(path)
    theme = other.plot_tabs.current_panel().plot_theme
    assert theme.data_color == DARK_THEME.data_color
    assert other.control_panel.theme_combo.currentText() == "Custom"


def test_foreign_project_asks_before_running_code(window, other, tmp_path, monkeypatch):
    marker = tmp_path / "ran.txt"
    window.control_panel.plot_button.click()
    canvas = window.plot_tabs.current_panel().canvas
    canvas.apply_code(canvas.code + f"open({str(marker)!r}, 'w').close()\n")
    path = str(tmp_path / "my.uwr")
    window.write_to(path)
    marker.unlink()

    questions = answer(monkeypatch, QMessageBox.StandardButton.No)
    assert not other.open_path(path)
    assert len(questions) == 1
    assert not marker.exists()

    answer(monkeypatch, QMessageBox.StandardButton.Yes)
    assert other.open_path(path)
    assert marker.exists()

    questions = answer(monkeypatch, QMessageBox.StandardButton.No)
    assert other.open_path(path)
    assert window.open_path(path)
    assert questions == []

    (tmp_path / "my.uwr").write_text(
        (tmp_path / "my.uwr").read_text(encoding="utf-8") + " ", encoding="utf-8"
    )
    assert not window.open_path(path)
    assert len(questions) == 1


def test_data_only_project_opens_without_question(window, other, tmp_path, monkeypatch):
    path = str(tmp_path / "my.uwr")
    window.write_to(path)
    questions = answer(monkeypatch, QMessageBox.StandardButton.No)
    assert other.open_path(path)
    assert questions == []


@pytest.mark.parametrize(
    "text",
    ["", "[]", "{}", '{"format": "other"}', '{"format": "origin-uwr", "version": 99}'],
)
def test_wrong_files_are_rejected(text):
    with pytest.raises(ProjectError):
        project_from_json(text)


def test_damaged_project_leaves_current_one(window, tmp_path, monkeypatch):
    path = tmp_path / "bad.uwr"
    data = json.loads(project_to_json(window.current_project()))
    data["sheets"][0]["table"]["formulas"] = {"A": "B", "B": "A"}
    path.write_text(json.dumps(data), encoding="utf-8")
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))

    window.open_file()

    assert "damaged" in warnings[0]
    assert window.table.cell_text(0, 0) == "1"


def test_failed_save_keeps_old_file(window, tmp_path, monkeypatch):
    path = tmp_path / "my.uwr"
    window.write_to(str(path))
    before = path.read_text(encoding="utf-8")

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr("origin_uwr.core.project.os.replace", fail)
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: None)
    window.table.enter_text(0, 0, "9")
    assert not window.write_to(str(path))
    assert path.read_text(encoding="utf-8") == before
    assert window.isWindowModified()


def test_every_kind_of_change_marks_project(window):
    actions = [
        lambda: window.plot_area.add_button.click(),
        lambda: window.control_panel.plot_button.click(),
        lambda: window.control_panel.theme_combo.setCurrentText("Dark"),
        lambda: window.python_window.editor.set_code("x = 1"),
        lambda: window.plot_tabs.close_plot(0),
        lambda: window.table.enter_text(0, 0, "77"),
    ]
    for action in actions:
        window.mark_saved()
        assert not window.isWindowModified()
        action()
        assert window.isWindowModified()


def test_undo_and_switching_tabs_do_not_mark_project(window):
    window.control_panel.plot_button.click()
    window.plot_area.add_button.click()
    window.control_panel.theme_combo.setCurrentText("Dark")
    window.mark_saved()

    window.plot_tabs.setCurrentIndex(0)
    window.table.enter_text(0, 0, "77")
    window.table.undo_stack.undo()
    assert not window.isWindowModified()


def test_csv_import_and_export(window, tmp_path, monkeypatch):
    path = tmp_path / "out.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(path), ""))
    window.table.set_formula("D", "A * 2")
    window.export_csv()
    assert window.isWindowModified()
    assert read_csv(path).rows[0] == ["1", "3,5", "", "2"]

    window.open_path(str(path))
    assert window.current_path is None
    assert window.windowTitle().startswith("out.csv")


def test_save_adds_project_suffix(window, tmp_path, monkeypatch):
    names = []

    def choose(parent, title, name, filters):
        names.append(name)
        return str(tmp_path / "lab"), ""

    monkeypatch.setattr(QFileDialog, "getSaveFileName", choose)
    assert window.save_file()
    assert names == ["data.uwr"]
    assert (tmp_path / "lab.uwr").exists()
    assert window.current_path.endswith("lab.uwr")
