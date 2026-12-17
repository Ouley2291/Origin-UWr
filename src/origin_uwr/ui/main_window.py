import csv
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..core import MODELS, fit, read_csv, write_csv
from .control_panel import ControlPanel
from .data_table import DataTable
from .formula_bar import FormulaBar
from .menu_bar import MenuBar
from .plot_area import MINIMIZED_WIDTH, PlotArea
from .plot_themes import ThemeLibrary
from .python_window import PythonWindow

CSV_FILTER = "CSV files (*.csv);;All files (*)"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1500, 850)
        self.current_path = None
        self.current_delimiter = ","

        self.create_menu_bar()
        self.create_central_widget()
        self.menu_bar.add_edit_menu(self.table.actions())
        self.python_window = PythonWindow(self)
        self.connect_signals()
        self.refresh_columns()
        self.mark_saved()

        self.statusBar().showMessage("Ready")


    def create_menu_bar(self):
        self.menu_bar = MenuBar(self)
        self.setMenuBar(self.menu_bar)


    def create_central_widget(self):
        self.table = DataTable()
        self.formula_bar = FormulaBar(self.table)
        self.theme_library = ThemeLibrary(parent=self)
        self.plot_area = PlotArea(self.theme_library, self.table)
        self.plot_tabs = self.plot_area.tabs
        self.control_panel = ControlPanel(self.theme_library)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.create_table_area())
        self.splitter.addWidget(self.plot_area)
        self.splitter.addWidget(self.wrap_in_scroll_area(self.control_panel))
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(1, False)
        self.splitter.setSizes([480, 680, 340])
        self.setCentralWidget(self.splitter)


    def create_table_area(self):
        area = QWidget()
        layout = QVBoxLayout(area)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.formula_bar)
        layout.addWidget(self.table, stretch=1)
        return area


    @staticmethod
    def wrap_in_scroll_area(widget):
        scroll_area = QScrollArea()
        scroll_area.setWidget(widget)
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setMinimumWidth(300)
        return scroll_area


    def connect_signals(self):
        self.menu_bar.new_requested.connect(self.new_table)
        self.menu_bar.open_requested.connect(self.open_file)
        self.menu_bar.save_requested.connect(self.save_file)
        self.menu_bar.save_as_requested.connect(self.save_file_as)
        self.menu_bar.python_requested.connect(self.open_python_window)
        self.menu_bar.quit_requested.connect(self.close)
        self.table.undo_stack.cleanChanged.connect(self.on_clean_changed)
        self.table.columns_changed.connect(self.refresh_columns)
        self.control_panel.plot_requested.connect(self.plot_columns)
        self.control_panel.fit_requested.connect(self.fit_columns)
        self.control_panel.plot_theme_changed.connect(self.plot_tabs.set_plot_theme)
        self.table.data_changed.connect(self.plot_tabs.refresh_columns)
        self.plot_tabs.columns_edited.connect(self.table.write_columns)
        self.plot_tabs.columns_changed.connect(self.update_fit_state)
        self.plot_tabs.plot_selected.connect(self.show_plot_controls)
        self.plot_area.minimized_changed.connect(self.resize_plot_area)


    def open_python_window(self):
        self.python_window.show()
        self.python_window.raise_()
        self.python_window.activateWindow()


    def refresh_columns(self):
        self.control_panel.set_columns(self.table.column_names())


    def show_plot_controls(self, panel):
        if panel.settings is not None:
            self.control_panel.apply_settings(panel.settings)
        self.control_panel.select_theme(panel.plot_theme.name)

        if panel.fit_result is None:
            self.control_panel.clear_result()
        else:
            self.control_panel.show_fit_result(panel.fit_result)
        self.update_fit_state()


    def update_fit_state(self):
        panel = self.plot_tabs.current_panel()
        self.control_panel.set_fit_outdated(panel.is_fit_outdated)


    def resize_plot_area(self, minimized):
        table, plots, controls = self.splitter.sizes()
        target = MINIMIZED_WIDTH if minimized else self.plot_area.full_width
        available = table + plots
        self.splitter.setSizes([max(available - target, 0), target, controls])


    def update_title(self):
        name = Path(self.current_path).name if self.current_path else "Untitled"
        self.setWindowTitle(f"{name}[*] - Origin UWr")


    def on_clean_changed(self, clean):
        self.setWindowModified(not clean)


    def mark_saved(self):
        self.table.undo_stack.setClean()
        self.setWindowModified(False)
        self.update_title()


    def confirm_discard_changes(self):
        has_unsaved_script = (
            self.current_path is None and self.python_window.has_script
        )
        if not self.isWindowModified() and not has_unsaved_script:
            return True

        answer = QMessageBox.question(
            self,
            "Unsaved changes",
            "This project has unsaved changes. Do you want to save them?",
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
        )

        if answer == QMessageBox.StandardButton.Save:
            return self.save_file()
        return answer == QMessageBox.StandardButton.Discard


    def closeEvent(self, event):
        if self.confirm_discard_changes():
            self.python_window.store_project(self.current_path)
            event.accept()
        else:
            event.ignore()


    def new_table(self):
        if not self.confirm_discard_changes():
            return

        self.python_window.store_project(self.current_path)
        self.table.reset_table()
        self.current_path = None
        self.python_window.load_project(None)
        self.current_delimiter = ","
        self.refresh_columns()
        self.plot_tabs.start_new_data()
        self.show_plot_controls(self.plot_tabs.current_panel())
        self.mark_saved()
        self.statusBar().showMessage("New table")


    def open_file(self):
        if not self.confirm_discard_changes():
            return

        path, _ = QFileDialog.getOpenFileName(self, "Open data", "", CSV_FILTER)

        if not path:
            self.statusBar().showMessage("Cancelled")
            return

        try:
            dataset = read_csv(path)
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            QMessageBox.warning(self, "Open data", f"Could not load file:\n{error}")
            self.statusBar().showMessage("Loading failed")
            return

        self.python_window.store_project(self.current_path)
        self.table.show_dataset(dataset)
        self.current_path = path
        self.python_window.load_project(path)
        self.current_delimiter = dataset.delimiter
        self.refresh_columns()
        self.plot_tabs.start_new_data()
        self.show_plot_controls(self.plot_tabs.current_panel())
        self.mark_saved()
        self.statusBar().showMessage(f"Loaded {dataset.row_count} rows from {path}")


    def save_file(self):
        if self.current_path is None:
            return self.save_file_as()
        return self.write_to(self.current_path)


    def save_file_as(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save data", self.current_path or "data.csv", CSV_FILTER
        )

        if not path:
            self.statusBar().showMessage("Cancelled")
            return False

        if not Path(path).suffix:
            path += ".csv"
        return self.write_to(path)


    def write_to(self, path):
        dataset = self.table.to_dataset(self.current_delimiter).trimmed()

        try:
            write_csv(path, dataset)
        except OSError as error:
            QMessageBox.warning(self, "Save data", f"Could not save file:\n{error}")
            self.statusBar().showMessage("Saving failed")
            return False

        self.current_path = path
        self.python_window.store_project(path)
        self.mark_saved()
        self.statusBar().showMessage(f"Saved {dataset.row_count} rows to {path}")
        return True


    def plot_columns(self, settings):
        try:
            self.draw_plot(settings)
        except ValueError as error:
            QMessageBox.warning(self, "Plot", str(error))


    def fit_columns(self, settings, model_name):
        try:
            self.draw_plot(settings, model_name)
        except ValueError as error:
            QMessageBox.warning(self, "Fit", str(error))


    def draw_plot(self, settings, model_name=None, title=None):
        points, data = self.read_data(settings)
        result = self.fit_points(points, model_name) if model_name else None

        if title:
            self.plot_tabs.select_or_add(title)
        if not self.confirm_replace_code():
            return result

        self.plot_area.restore()
        panel = self.plot_tabs.current_panel()
        if result is None:
            panel.show_plot(data, settings)
            status = f"Plotted {points.point_count} points"
        else:
            panel.show_fit(data, result, settings)
            status = self.fit_status(model_name, result)
        self.show_plot_controls(panel)
        self.statusBar().showMessage(status)
        return result


    @staticmethod
    def fit_points(points, model_name):
        return fit(
            MODELS[model_name],
            points.x,
            points.y,
            points.y_errors,
            points.x_errors,
        )


    def confirm_replace_code(self):
        if not self.plot_tabs.current_panel().has_custom_code:
            return True

        answer = QMessageBox.question(
            self,
            "Replace plot code",
            "You have edited the code of this plot. Replace it with a new plot?",
        )
        return answer == QMessageBox.StandardButton.Yes


    def read_data(self, settings):
        dataset = self.table.to_dataset()
        selection = (
            settings.x_column,
            settings.y_column,
            settings.x_error,
            settings.y_error,
        )
        return dataset.xy_data(*selection), dataset.plot_data(*selection)


    @staticmethod
    def fit_status(model_name, result):
        status = f"{model_name} fit: R² = {result.r_squared:.6f}"
        if result.reduced_chi_squared is not None:
            status += f", χ²/ndf = {result.reduced_chi_squared:.4g}"
        return status
