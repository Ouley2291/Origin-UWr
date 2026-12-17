import pytest
from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QInputDialog, QMessageBox

from origin_uwr.core import Dataset, Uncertainty
from origin_uwr.ui import MainWindow
from origin_uwr.ui.plot_themes import DARK_THEME


@pytest.fixture
def window(qapp, tmp_path):
    window = MainWindow()
    window.theme_library.settings = QSettings(
        str(tmp_path / "settings.ini"), QSettings.Format.IniFormat
    )
    rows = [[str(i), str(2 * i + 1), str(i * i)] for i in range(1, 9)]
    window.table.show_dataset(Dataset(["x", "y", "z"], rows))
    window.refresh_columns()
    window.show()
    qapp.processEvents()
    yield window
    window.mark_saved()
    window.close()


def titles(window):
    tabs = window.plot_tabs
    return [tabs.tabText(i) for i in range(tabs.count())]


def test_new_plots_get_first_free_number(window):
    window.plot_area.add_button.click()
    window.plot_area.add_button.click()
    assert titles(window) == ["Plot 1", "Plot 2", "Plot 3"]

    window.plot_tabs.close_plot(1)
    window.plot_area.add_button.click()
    assert titles(window) == ["Plot 1", "Plot 3", "Plot 2"]


def test_closing_last_plot_leaves_an_empty_one(window, qapp):
    window.control_panel.plot_button.click()
    window.plot_tabs.close_plot(0)
    qapp.processEvents()

    assert titles(window) == ["Plot 1"]
    assert window.plot_tabs.current_panel().is_empty


def test_rename(window, monkeypatch):
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: (" Ohm ", True))
    window.plot_tabs.rename_plot(0)
    assert titles(window) == ["Ohm"]

    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("  ", True))
    window.plot_tabs.rename_plot(0)
    assert titles(window) == ["Ohm"]


def test_switching_restores_settings_theme_and_fit(window):
    controls = window.control_panel
    controls.y_error_input.set_uncertainty(Uncertainty.constant(0.25))
    controls.fit_panel.fit_button.click()
    first_result = controls.fit_panel.result_view.toPlainText()

    window.plot_area.add_button.click()
    assert controls.fit_panel.result_view.toPlainText() == ""
    controls.y_combo.setCurrentIndex(2)
    controls.y_error_input.set_uncertainty(None)
    controls.theme_combo.setCurrentText("Dark")
    controls.plot_button.click()

    window.plot_tabs.setCurrentIndex(0)
    assert controls.y_combo.currentIndex() == 1
    assert controls.y_error_input.uncertainty() == Uncertainty.constant(0.25)
    assert controls.theme_combo.currentText() == "App"
    assert controls.fit_panel.result_view.toPlainText() == first_result

    window.plot_tabs.setCurrentIndex(1)
    assert controls.y_combo.currentIndex() == 2
    assert window.plot_tabs.current_panel().plot_theme == DARK_THEME


def test_minimize_gives_space_to_table_and_restores(window, qapp):
    before = window.splitter.sizes()

    window.plot_area.minimize_button.click()
    qapp.processEvents()
    minimized = window.splitter.sizes()
    assert minimized[1] <= 32
    assert minimized[0] > before[0]
    assert minimized[2] == before[2]

    window.plot_area.restore_button.click()
    qapp.processEvents()
    assert window.splitter.sizes() == before


def test_plotting_restores_minimized_area(window):
    window.plot_area.minimize()
    window.control_panel.plot_button.click()

    assert not window.plot_area.is_minimized


def test_new_project_starts_with_one_empty_plot(window, monkeypatch):
    monkeypatch.setattr(window, "confirm_discard_changes", lambda: True)
    window.plot_area.add_button.click()
    window.control_panel.plot_button.click()
    window.new_table()

    assert titles(window) == ["Plot 1"]
    assert window.plot_tabs.current_panel().is_empty


def test_editing_custom_theme_updates_every_custom_plot(window):
    window.control_panel.select_theme("Custom")
    window.plot_area.add_button.click()
    window.theme_library.set_custom(DARK_THEME)

    colors = {panel.plot_theme.data_color for panel in window.plot_tabs.panels()}
    assert colors == {DARK_THEME.data_color}


def test_plotting_asks_before_replacing_edited_code(window, monkeypatch):
    button = window.control_panel.plot_button
    button.click()
    window.plot_area.code_button.click()
    panel = window.plot_tabs.current_panel()
    panel.code_dialog.editor.set_code("ax.set_title('Mine')")
    panel.code_dialog.run_button.click()

    answers = iter([QMessageBox.StandardButton.No, QMessageBox.StandardButton.Yes])
    monkeypatch.setattr(QMessageBox, "question", lambda *args: next(answers))
    button.click()
    assert panel.canvas.axes.get_title() == "Mine"
    button.click()
    assert panel.canvas.axes.get_title() == "y vs x"


def test_closing_plot_with_open_code_window(window, qapp):
    window.plot_area.code_button.click()
    window.plot_tabs.close_plot(0)
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    assert titles(window) == ["Plot 1"]
