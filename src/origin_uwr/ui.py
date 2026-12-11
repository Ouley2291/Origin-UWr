from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMenuBar


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Origin UWr")
        self.resize(1000, 700)

        self.create_menu_bar()
        self.connect_menu_signals()

        self.statusBar().showMessage("Ready")


    def create_menu_bar(self):
        self.menu_bar = MenuBar(self)
        self.setMenuBar(self.menu_bar)


    def connect_menu_signals(self):
        self.menu_bar.open_requested.connect(self.open_file)
        self.menu_bar.quit_requested.connect(self.close)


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
        
        self.statusBar().showMessage(f"Selected: {path}")


class MenuBar(QMenuBar):
    open_requested = Signal()
    quit_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.create_actions()
        self.create_menus()
        self.connect_actions()


    def create_actions(self):
        self.open_action = QAction("&Open…", self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.setStatusTip("Load data from a CSV file")

        self.quit_action = QAction("&Quit", self)
        self.quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        self.quit_action.setStatusTip("Close the application")


    def create_menus(self):
        self.file_menu = self.addMenu("&File")
        self.file_menu.addAction(self.open_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.quit_action)


    def connect_actions(self):
        self.open_action.triggered.connect(self.open_requested)
        self.quit_action.triggered.connect(self.quit_requested)
