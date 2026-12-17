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

from ..core import (
    MODELS,
    PROJECT_SUFFIX,
    Dataset,
    Project,
    ProjectError,
    column_letter,
    default_plot_title,
    fit,
    plot_call,
    project_from_json,
    read_csv,
    write_csv,
    write_project,
)
from .control_panel import ControlPanel
from .data_table import DataTable
from .formula_bar import FormulaBar
from .menu_bar import MenuBar
from .plot_area import MINIMIZED_WIDTH, PlotArea
from .plot_themes import ThemeLibrary
from .project_trust import is_trusted, trust_project
from .python_window import PythonWindow

CSV_FILTER = "CSV files (*.csv);;All files (*)"
PROJECT_FILTER = "Origin UWr projects (*.uwr)"
OPEN_FILTER = (
    "Projects and data (*.uwr *.csv);;Origin UWr projects (*.uwr);;"
    "CSV files (*.csv);;All files (*)"
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1500, 850)
        self.current_path = None
        self.data_name = "Untitled"
        self.current_delimiter = ","
        self.has_other_changes = False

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
        self.menu_bar.export_requested.connect(self.export_csv)
        self.menu_bar.python_requested.connect(self.open_python_window)
        self.menu_bar.quit_requested.connect(self.close)
        self.table.undo_stack.cleanChanged.connect(self.on_clean_changed)
        self.table.columns_changed.connect(self.refresh_columns)
        self.control_panel.plot_requested.connect(self.plot_columns)
        self.control_panel.fit_requested.connect(self.fit_columns)
        self.control_panel.plot_theme_changed.connect(self.plot_tabs.set_plot_theme)
        self.table.column_renamed.connect(self.on_column_renamed)
        self.table.data_changed.connect(self.plot_tabs.refresh_columns)
        self.plot_tabs.columns_edited.connect(self.table.write_columns)
        self.plot_tabs.columns_changed.connect(self.update_fit_state)
        self.plot_tabs.plots_changed.connect(self.mark_changed)
        self.plot_tabs.plot_closed.connect(self.on_plot_closed)
        self.plot_tabs.plot_renamed.connect(self.on_plot_renamed)
        self.python_window.script_changed.connect(self.mark_changed)
        self.plot_tabs.plot_selected.connect(self.show_plot_controls)
        self.plot_area.minimized_changed.connect(self.resize_plot_area)


    def open_python_window(self):
        self.python_window.show()
        self.python_window.raise_()
        self.python_window.activateWindow()


    def refresh_columns(self):
        self.control_panel.set_columns(self.table.column_names())


    def on_column_renamed(self, column, old_name, new_name):
        self.control_panel.rename_column(column, new_name)
        names = self.table.column_names()
        for panel in self.plot_tabs.panels():
            panel.rename_column(column, old_name, names)


    def show_plot_controls(self, panel):
        if panel.settings is not None:
            self.control_panel.apply_settings(panel.settings)
        self.control_panel.show_theme(panel.plot_theme.name)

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
        name = Path(self.current_path).name if self.current_path else self.data_name
        self.setWindowTitle(f"{name}[*] - Origin UWr")


    def on_clean_changed(self, clean):
        self.setWindowModified(not clean or self.has_other_changes)


    def mark_changed(self):
        self.has_other_changes = True
        self.setWindowModified(True)


    def mark_saved(self):
        self.has_other_changes = False
        self.table.undo_stack.setClean()
        self.setWindowModified(False)
        self.update_title()


    def confirm_discard_changes(self):
        if not self.isWindowModified():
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
            event.accept()
        else:
            event.ignore()


    def new_table(self):
        if not self.confirm_discard_changes():
            return
        self.show_project(Project(Dataset()), name="Untitled")
        self.statusBar().showMessage("New project")


    def open_file(self):
        if not self.confirm_discard_changes():
            return

        path, _ = QFileDialog.getOpenFileName(self, "Open", "", OPEN_FILTER)
        if not path:
            self.statusBar().showMessage("Cancelled")
            return

        try:
            opened = self.open_path(path)
        except (OSError, UnicodeDecodeError, csv.Error, ProjectError) as error:
            QMessageBox.warning(self, "Open", f"Could not open file:\n{error}")
            opened = False
        self.statusBar().showMessage(
            f"Opened {path}" if opened else "The file was not opened"
        )


    def open_path(self, path):
        if Path(path).suffix.lower() == PROJECT_SUFFIX:
            return self.open_project(path)

        script = self.python_window.old_script(path)
        project = Project(read_csv(path), script=script)
        self.show_project(project, name=Path(path).name)
        return True


    def open_project(self, path):
        text = Path(path).read_text(encoding="utf-8")
        project = project_from_json(text)
        settings = self.theme_library.settings
        if project.has_code and not is_trusted(settings, path, text):
            if not self.confirm_trust():
                return False
            trust_project(settings, path, text)
        self.show_project(project, path=path)
        return True


    def confirm_trust(self):
        answer = QMessageBox.question(
            self,
            "Open project",
            "This project contains Python code and was not saved on this computer, "
            "or was changed outside the app. The code has full access to your files.\n\n"
            "Do you trust its author and want to open it?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes


    def show_project(self, project, path=None, name=""):
        self.current_path = path
        self.data_name = name
        self.current_delimiter = project.dataset.delimiter
        self.table.show_dataset(project.dataset, project.formulas)
        self.refresh_columns()
        self.plot_tabs.restore_state(project.plots, project.current_plot)
        self.python_window.load_script(project.script)
        self.mark_saved()


    def current_project(self):
        return Project(
            dataset=self.table.to_dataset(self.current_delimiter).trimmed(),
            formulas=self.table.formulas,
            script=self.python_window.script,
            plots=self.plot_tabs.save_state(),
            current_plot=self.plot_tabs.currentIndex(),
        )


    def save_file(self):
        if self.current_path is None:
            return self.save_file_as()
        return self.write_to(self.current_path)


    def save_file_as(self):
        name = self.current_path or str(
            Path(self.data_name).with_suffix(PROJECT_SUFFIX)
        )
        path, _ = QFileDialog.getSaveFileName(
            self, "Save project", name, PROJECT_FILTER
        )

        if not path:
            self.statusBar().showMessage("Cancelled")
            return False

        if Path(path).suffix.lower() != PROJECT_SUFFIX:
            path += PROJECT_SUFFIX
        return self.write_to(path)


    def write_to(self, path):
        try:
            text = write_project(path, self.current_project())
        except OSError as error:
            QMessageBox.warning(self, "Save project", f"Could not save file:\n{error}")
            self.statusBar().showMessage("Saving failed")
            return False

        trust_project(self.theme_library.settings, path, text)
        self.current_path = path
        self.mark_saved()
        self.statusBar().showMessage(f"Saved {path}")
        return True


    def export_csv(self):
        name = Path(self.current_path or self.data_name).with_suffix(".csv")
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", str(name), CSV_FILTER
        )
        if not path:
            self.statusBar().showMessage("Cancelled")
            return
        if not Path(path).suffix:
            path += ".csv"

        dataset = self.table.to_dataset(self.current_delimiter).trimmed()
        try:
            write_csv(path, dataset)
        except OSError as error:
            QMessageBox.warning(self, "Export CSV", f"Could not save file:\n{error}")
            return
        self.statusBar().showMessage(f"Exported {dataset.row_count} rows to {path}")


    def plot_columns(self, settings):
        try:
            self.draw_from_controls(settings)
        except ValueError as error:
            QMessageBox.warning(self, "Plot", str(error))


    def fit_columns(self, settings, model_name):
        try:
            self.draw_from_controls(settings, model_name)
        except ValueError as error:
            QMessageBox.warning(self, "Fit", str(error))


    def draw_from_controls(self, settings, model_name=None):
        self.draw_plot(settings, model_name)
        panel = self.plot_tabs.current_panel()
        if panel.settings is not settings:
            return

        old_title = self.plot_tabs.current_title()
        self.plot_tabs.name_current_plot(
            default_plot_title(
                column_letter(settings.x_column), column_letter(settings.y_column)
            )
        )
        call = self.plot_code(panel, self.plot_tabs.current_title())
        self.python_window.replace_plot_call(old_title, call)


    @staticmethod
    def plot_code(panel, title):
        settings = panel.settings
        errors = [
            Dataset.error_source(error)
            for error in (settings.x_error, settings.y_error)
        ]
        return plot_call(
            column_letter(settings.x_column),
            column_letter(settings.y_column),
            settings.style,
            panel.fit_result.model.name if panel.fit_result else None,
            *errors,
            title=title,
        )


    def on_plot_closed(self, title):
        self.python_window.replace_plot_call(title, None)


    def on_plot_renamed(self, panel, old_title, title):
        if panel.settings is not None:
            call = self.plot_code(panel, title)
            self.python_window.replace_plot_call(old_title, call, append=False)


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
