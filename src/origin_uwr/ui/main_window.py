import csv

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QSplitter

from ..core import MODELS, fit, read_csv
from .data_table import DataTable
from .menu_bar import MenuBar
from .plot_panel import PlotPanel


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Origin UWr")
        self.resize(1200, 700)

        self.create_menu_bar()
        self.create_central_widget()
        self.connect_signals()
        self.refresh_columns()

        self.statusBar().showMessage("Ready")


    def create_menu_bar(self):
        self.menu_bar = MenuBar(self)
        self.setMenuBar(self.menu_bar)


    def create_central_widget(self):
        self.table = DataTable()
        self.plot_panel = PlotPanel()

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.table)
        splitter.addWidget(self.plot_panel)
        splitter.setSizes([500, 700])
        self.setCentralWidget(splitter)


    def connect_signals(self):
        self.menu_bar.new_requested.connect(self.new_table)
        self.menu_bar.open_requested.connect(self.open_file)
        self.menu_bar.quit_requested.connect(self.close)
        self.plot_panel.plot_requested.connect(self.plot_columns)
        self.plot_panel.fit_requested.connect(self.fit_columns)


    def refresh_columns(self):
        self.plot_panel.set_columns(self.table.column_names())


    def new_table(self):
        self.table.reset_table()
        self.refresh_columns()
        self.plot_panel.clear_plot()
        self.statusBar().showMessage("New table")


    def open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open data",
            "",
            "CSV files (*.csv);;All files (*)"
        )

        if not path:
            self.statusBar().showMessage("Cancelled")
            return

        try:
            dataset = read_csv(path)
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            QMessageBox.warning(self, "Open data", f"Could not load file:\n{error}")
            self.statusBar().showMessage("Loading failed")
            return

        self.table.show_dataset(dataset)
        self.refresh_columns()
        self.plot_panel.clear_plot()
        self.statusBar().showMessage(f"Loaded {dataset.row_count} rows from {path}")


    def plot_columns(self, x_index, y_index):
        dataset = self.table.to_dataset()

        try:
            x, y = dataset.xy_data(x_index, y_index)
        except ValueError as error:
            QMessageBox.warning(self, "Plot", str(error))
            return

        self.plot_panel.show_plot(
            x, y, dataset.column_name(x_index), dataset.column_name(y_index)
        )
        self.statusBar().showMessage(f"Plotted {len(x)} points")


    def fit_columns(self, x_index, y_index, model_name):
        dataset = self.table.to_dataset()

        try:
            x, y = dataset.xy_data(x_index, y_index)
            result = fit(MODELS[model_name], x, y)
        except ValueError as error:
            QMessageBox.warning(self, "Fit", str(error))
            return

        self.plot_panel.show_fit(
            x, y, dataset.column_name(x_index), dataset.column_name(y_index), result
        )
        self.statusBar().showMessage(
            f"{model_name} fit: R² = {result.r_squared:.6f}"
        )
