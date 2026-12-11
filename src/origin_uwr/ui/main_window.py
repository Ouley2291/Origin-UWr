import csv

from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox

from .data_table import DataTable
from .menu_bar import MenuBar


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Origin UWr")
        self.resize(1000, 700)

        self.create_menu_bar()
        self.create_central_widget()
        self.connect_menu_signals()

        self.statusBar().showMessage("Ready")


    def create_menu_bar(self):
        self.menu_bar = MenuBar(self)
        self.setMenuBar(self.menu_bar)


    def create_central_widget(self):
        self.table = DataTable(parent=self)
        self.setCentralWidget(self.table)


    def connect_menu_signals(self):
        self.menu_bar.new_requested.connect(self.new_table)
        self.menu_bar.open_requested.connect(self.open_file)
        self.menu_bar.quit_requested.connect(self.close)


    def new_table(self):
        self.table.reset_table()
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
            self.table.load_csv(path)
        except (OSError, UnicodeDecodeError, csv.Error) as error:
            QMessageBox.warning(self, "Open data", f"Could not load file:\n{error}")
            self.statusBar().showMessage("Loading failed")
            return

        self.statusBar().showMessage(
            f"Loaded {self.table.rowCount()} rows from {path}"
        )
