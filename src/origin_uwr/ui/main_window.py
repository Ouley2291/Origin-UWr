import csv
from dataclasses import replace
from functools import partial
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
)

from ..core import (
    PROJECT_SUFFIX,
    Dataset,
    PlotSettings,
    Project,
    Sheet,
    column_letter,
    default_plot_title,
    find_model,
    fit,
    plot_call,
    project_from_json,
    read_tables,
    replace_plot_call,
    write_csv,
    write_project,
)
from .control_panel import ControlPanel
from .menu_bar import MenuBar
from .plot_area import MINIMIZED_WIDTH, PlotArea
from .plot_themes import ThemeLibrary
from .project_trust import is_trusted, trust_project
from .python_window import PythonWindow
from .sheet_tabs import SheetTabs

CSV_FILTER = "CSV files (*.csv);;All files (*)"
PROJECT_FILTER = "Origin UWr projects (*.uwr)"
OPEN_FILTER = (
    "Projects and data (*.uwr *.xlsx *.xlsm *.csv);;Origin UWr projects (*.uwr);;"
    "Excel files (*.xlsx *.xlsm);;CSV files (*.csv);;All files (*)"
)
IMPORT_FILTER = "Data files (*.xlsx *.xlsm *.csv);;All files (*)"
OTHER_SHEET = (
    "All series of one plot must come from the same sheet.\n\n"
    "You can copy the data here first, for example in the Python window:\n"
    "C = sheet('Sheet1')['B']"
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1500, 850)
        self.current_path = None
        self.data_name = "Untitled"
        self.active_page = None
        self.has_other_changes = False

        self.create_menu_bar()
        self.create_central_widget()
        self.python_window = PythonWindow(self)
        self.connect_signals()
        self.connect_sheet(self.sheets.page)
        self.on_sheet_selected()
        self.mark_saved()

        self.statusBar().showMessage("Ready")


    def create_menu_bar(self):
        self.menu_bar = MenuBar(self)
        self.setMenuBar(self.menu_bar)


    def create_central_widget(self):
        self.sheets = SheetTabs()
        self.theme_library = ThemeLibrary(parent=self)
        self.plot_area = PlotArea(self.theme_library, self.table)
        self.plot_tabs = self.plot_area.tabs
        self.control_panel = ControlPanel(self.theme_library)

        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.sheets)
        self.splitter.addWidget(self.plot_area)
        self.splitter.addWidget(self.wrap_in_scroll_area(self.control_panel))
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(1, False)
        self.splitter.setSizes([480, 680, 340])
        self.setCentralWidget(self.splitter)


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
        self.menu_bar.import_requested.connect(self.import_sheets)
        self.sheets.sheet_added.connect(self.connect_sheet)
        self.sheets.sheet_selected.connect(self.on_sheet_selected)
        self.sheets.sheet_closing.connect(self.on_sheet_closing)
        self.sheets.sheets_changed.connect(self.on_sheets_changed)
        self.control_panel.plot_requested.connect(self.plot_columns)
        self.control_panel.add_requested.connect(self.add_series)
        self.control_panel.uncertainties_requested.connect(self.set_uncertainties)
        self.control_panel.range_requested.connect(self.pick_range)
        self.plot_tabs.range_picked.connect(self.on_range_picked)
        self.control_panel.fit_requested.connect(self.fit_series)
        self.control_panel.remove_fit_requested.connect(self.remove_fit)
        self.control_panel.columns_chosen.connect(self.on_columns_chosen)
        self.control_panel.plot_theme_changed.connect(self.plot_tabs.set_plot_theme)
        self.plot_tabs.columns_changed.connect(self.update_fit_state)
        self.plot_tabs.plots_changed.connect(self.mark_changed)
        self.plot_tabs.plot_closed.connect(self.on_plot_closed)
        self.plot_tabs.plot_renamed.connect(self.on_plot_renamed)
        self.python_window.script_changed.connect(self.mark_changed)
        self.plot_tabs.plot_selected.connect(self.on_plot_selected)
        self.plot_area.minimized_changed.connect(self.resize_plot_area)


    @property
    def table(self):
        return self.sheets.page.table


    @property
    def formula_bar(self):
        return self.sheets.page.formula_bar


    def connect_sheet(self, page):
        table = page.table
        table.undo_stack.cleanChanged.connect(self.on_clean_changed)
        table.columns_changed.connect(partial(self.on_columns_changed, table))
        table.column_renamed.connect(partial(self.on_column_renamed, table))
        table.data_changed.connect(partial(self.on_data_changed, table))


    def on_columns_changed(self, table):
        if table is self.table:
            self.refresh_columns()


    def on_data_changed(self, table):
        self.plot_tabs.refresh_columns()
        if table is self.table:
            self.python_window.on_table_changed()


    def on_sheet_selected(self):
        self.keep_script()
        self.active_page = self.sheets.page
        self.plot_tabs.column_source = self.table
        self.menu_bar.show_edit_actions(self.table.actions())
        self.refresh_columns()
        self.python_window.load_script(self.active_page.script)
        self.show_sheet_name()

        panel = self.plot_tabs.current_panel()
        if self.plot_tabs.is_current_source(panel):
            self.show_plot_controls(panel)


    def keep_script(self):
        if self.active_page is not None:
            self.active_page.script = self.python_window.script


    def show_sheet_name(self):
        self.python_window.setWindowTitle(f"Python - {self.sheets.current_name()}")


    def on_sheet_closing(self, page):
        self.plot_tabs.close_plots_of(page.table)


    def on_sheets_changed(self):
        self.show_sheet_name()
        self.mark_changed()


    def open_python_window(self):
        self.python_window.show()
        self.python_window.raise_()
        self.python_window.activateWindow()


    def refresh_columns(self):
        self.control_panel.set_columns(self.table.column_names())


    def on_column_renamed(self, table, column, old_name, new_name):
        if table is self.table:
            self.control_panel.rename_column(column, new_name)
        names = table.column_names()
        for panel in self.plot_tabs.panels():
            if panel.canvas.column_source is table:
                panel.rename_column(column, old_name, names)
        panel = self.plot_tabs.current_panel()
        if panel.fits and table is self.table and self.shown_settings():
            self.control_panel.show_fit_results(
                panel.fit_summary(names), panel.settings.residuals
            )
            self.update_fit_state()


    def on_plot_selected(self, panel):
        self.control_panel.fit_panel.show_range(None)
        self.show_plot_controls(panel)


    def show_plot_controls(self, panel):
        if panel.settings is not None and not self.plot_tabs.is_current_source(panel):
            self.sheets.setCurrentWidget(
                self.sheets.find_page(panel.canvas.column_source)
            )
            return
        if panel.settings is not None:
            self.control_panel.apply_series(panel.settings.series[panel.active_series])
        else:
            self.control_panel.show_new_series()
        self.control_panel.show_theme(panel.plot_theme.name)

        if panel.fits:
            self.control_panel.show_fit_results(
                panel.fit_summary(self.table.column_names()), panel.settings.residuals
            )
        else:
            self.control_panel.clear_result()
        self.update_fit_state()


    def on_columns_chosen(self):
        self.control_panel.fit_panel.show_range(None)
        panel = self.plot_tabs.current_panel()
        shown = self.shown_settings()
        index = shown.find(self.control_panel.columns()) if shown else None
        if index is None:
            self.control_panel.show_new_series()
            return
        panel.active_series = index
        self.control_panel.apply_series(shown.series[index])


    def shown_settings(self):
        panel = self.plot_tabs.current_panel()
        return panel.settings if self.plot_tabs.is_current_source(panel) else None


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


    def on_clean_changed(self, *args):
        is_clean = all(table.undo_stack.isClean() for table in self.sheets.tables())
        self.setWindowModified(not is_clean or self.has_other_changes)


    def mark_changed(self):
        self.has_other_changes = True
        self.setWindowModified(True)


    def mark_saved(self):
        self.has_other_changes = False
        for table in self.sheets.tables():
            table.undo_stack.setClean()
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
        self.show_project(Project(), name="Untitled")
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
        except (OSError, ValueError, csv.Error) as error:
            QMessageBox.warning(self, "Open", f"Could not open file:\n{error}")
            opened = False
        self.statusBar().showMessage(
            f"Opened {path}" if opened else "The file was not opened"
        )


    def open_path(self, path):
        if Path(path).suffix.lower() == PROJECT_SUFFIX:
            return self.open_project(path)

        sheets = self.read_sheets(path)
        sheets[0].script = self.python_window.old_script(path)
        self.show_project(Project(sheets), name=Path(path).name)
        return True


    @staticmethod
    def read_sheets(path):
        return [Sheet(name, dataset) for name, dataset in read_tables(path).items()]


    def import_sheets(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Import as sheets", "", IMPORT_FILTER
        )
        if not path:
            self.statusBar().showMessage("Cancelled")
            return
        try:
            sheets = self.read_sheets(path)
        except (OSError, ValueError, csv.Error) as error:
            QMessageBox.warning(self, "Import", f"Could not open file:\n{error}")
            return
        self.sheets.add_sheets(sheets)
        self.statusBar().showMessage(
            f"Imported {', '.join(sheet.name for sheet in sheets)}"
        )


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
        self.active_page = None
        self.sheets.replace_sheets(project.sheets)
        self.plot_tabs.column_source = self.table
        self.plot_tabs.restore_state(
            project.plots, project.current_plot, self.sheets.tables()
        )
        self.sheets.setCurrentIndex(project.current_sheet)
        self.on_sheet_selected()
        self.mark_saved()


    def current_project(self):
        self.keep_script()
        sheets = [
            page.to_sheet(name)
            for page, name in zip(
                self.sheets.pages(), self.sheets.names(), strict=True
            )
        ]
        return Project(
            sheets=sheets,
            plots=self.plot_tabs.save_state(self.sheets.tables()),
            current_plot=self.plot_tabs.currentIndex(),
            current_sheet=self.sheets.currentIndex(),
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
        if self.sheets.count() > 1:
            name = name.with_name(f"{name.stem} {self.sheets.current_name()}.csv")
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", str(name), CSV_FILTER
        )
        if not path:
            self.statusBar().showMessage("Cancelled")
            return
        if not Path(path).suffix:
            path += ".csv"

        dataset = self.table.to_dataset(self.sheets.page.delimiter).trimmed()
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


    def fit_series(self, series, residuals):
        shown = self.shown_settings() or PlotSettings(())
        settings = replace(shown.with_series(series), residuals=residuals)
        self.draw_series("Fit", settings, series)


    def remove_fit(self):
        shown = self.shown_settings()
        index = shown.find(self.control_panel.columns()) if shown else None
        if index is None or shown.series[index].fit is None:
            self.statusBar().showMessage("The chosen data has no fit")
            return
        series = replace(shown.series[index], fit=None)
        self.draw_series("Remove fit", shown.with_series(series), series)


    def draw_series(self, title, settings, series):
        try:
            self.draw_from_controls(settings, settings.find(series.columns))
        except ValueError as error:
            QMessageBox.warning(self, title, str(error))


    def add_series(self, series):
        panel = self.plot_tabs.current_panel()
        settings = panel.settings
        if settings is not None and not self.plot_tabs.is_current_source(panel):
            QMessageBox.warning(self, "Add to plot", OTHER_SHEET)
            return
        if settings is None:
            self.plot_columns(PlotSettings((series,)))
            return
        index = settings.find(series.columns)
        if index is not None:
            series = replace(series, fit=settings.series[index].fit)
        self.draw_series("Add to plot", settings.with_series(series), series)


    def set_uncertainties(self, series):
        shown = self.shown_settings()
        index = shown.find(series.columns) if shown else None
        if index is not None:
            plotted = replace(
                shown.series[index], x_error=series.x_error, y_error=series.y_error
            )
            self.draw_series("Uncertainties", shown.with_series(plotted), plotted)
        elif series.has_uncertainties:
            self.add_series(series)
        else:
            self.statusBar().showMessage("Choose Column or Value first")


    def pick_range(self):
        panel = self.plot_tabs.current_panel()
        if not panel.canvas.has_plot:
            self.statusBar().showMessage("Plot the data first, then pick the range")
            return
        self.plot_area.restore()
        panel.canvas.pick_range()
        self.statusBar().showMessage("Drag across the plot to choose the X range")


    def on_range_picked(self, low, high):
        x_range = tuple(float(f"{value:.4g}") for value in (low, high))
        self.control_panel.fit_panel.show_range(x_range)
        self.statusBar().showMessage("Range selected, now click Fit")


    def draw_from_controls(self, settings, active=None):
        self.draw_plot(settings, active=active)
        panel = self.plot_tabs.current_panel()
        if panel.settings is not settings:
            return

        old_title = self.plot_tabs.current_title()
        self.plot_tabs.name_current_plot(default_plot_title(*self.letters(settings)))
        call = self.plot_code(panel, self.plot_tabs.current_title())
        self.python_window.replace_plot_call(old_title, call)


    @staticmethod
    def letters(settings):
        return (
            [column_letter(series.x_column) for series in settings.series],
            [column_letter(series.y_column) for series in settings.series],
        )


    def plot_code(self, panel, title):
        settings = panel.settings
        fits = [series.fit for series in settings.series]
        return plot_call(
            *self.letters(settings),
            [series.style for series in settings.series],
            [None if fit is None else fit.model for fit in fits],
            [Dataset.error_source(series.x_error) for series in settings.series],
            [Dataset.error_source(series.y_error) for series in settings.series],
            title,
            [None if fit is None else fit.x_range for fit in fits],
            settings.residuals,
        )


    def replace_plot_call(self, panel, title, call, append=True):
        page = self.sheets.find_page(panel.canvas.column_source)
        if page is self.active_page:
            self.python_window.replace_plot_call(title, call, append)
        else:
            page.script = replace_plot_call(page.script, title, call, append)


    def on_plot_closed(self, panel, title):
        self.replace_plot_call(panel, title, None)


    def on_plot_renamed(self, panel, old_title, title):
        if panel.settings is not None:
            call = self.plot_code(panel, title)
            self.replace_plot_call(panel, old_title, call, append=False)


    def draw_plot(self, settings, title=None, active=None):
        points, plots = self.read_data(settings)
        results = self.fit_all(points, settings)

        if title:
            self.plot_tabs.select_or_add(title)
        self.plot_tabs.prepare_panel()
        if not self.confirm_replace_code():
            return results

        self.plot_area.restore()
        panel = self.plot_tabs.current_panel()
        panel.show_plot(plots, settings, results)
        if active is not None:
            panel.active_series = active
        self.show_plot_controls(panel)
        result = results.get(panel.active_series)
        self.statusBar().showMessage(
            self.fit_status(result) if result else self.plot_status(points)
        )
        return results


    def fit_all(self, points, settings):
        results = {}
        for index in settings.fitted:
            series = settings.series[index]
            try:
                results[index] = self.fit_points(points[index], series.fit)
            except ValueError as error:
                if len(settings.series) == 1:
                    raise
                name = self.table.column_name(series.y_column)
                raise ValueError(f"{name}: {error}") from error
        return results


    @staticmethod
    def fit_points(points, settings):
        return fit(
            find_model(settings.model),
            points.x,
            points.y,
            points.y_errors,
            points.x_errors,
            settings.x_range,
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
        selections = [
            (*series.columns, series.x_error, series.y_error)
            for series in settings.series
        ]
        return (
            [dataset.xy_data(*selection) for selection in selections],
            [dataset.plot_data(*selection) for selection in selections],
        )


    @staticmethod
    def plot_status(points):
        count = sum(item.point_count for item in points)
        series = f" in {len(points)} series" if len(points) > 1 else ""
        return f"Plotted {count} points{series}"


    @staticmethod
    def fit_status(result):
        status = f"{result.model.name} fit: R² = {result.r_squared:.6f}"
        if result.reduced_chi_squared is not None:
            status += f", χ²/ndf = {result.reduced_chi_squared:.4g}"
        return status
