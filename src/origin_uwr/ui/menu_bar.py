from PySide6.QtCore import Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenuBar


class MenuBar(QMenuBar):
    new_requested = Signal()
    open_requested = Signal()
    save_requested = Signal()
    save_as_requested = Signal()
    import_requested = Signal()
    export_requested = Signal()
    quit_requested = Signal()
    python_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        self.create_actions()
        self.create_menus()
        self.connect_actions()


    def create_actions(self):
        self.new_action = QAction("&New", self)
        self.new_action.setShortcut(QKeySequence.StandardKey.New)
        self.new_action.setStatusTip("Start a new project")

        self.open_action = QAction("&Open…", self)
        self.open_action.setShortcut(QKeySequence.StandardKey.Open)
        self.open_action.setStatusTip("Open a project, an Excel file or a CSV file")

        self.save_action = QAction("&Save", self)
        self.save_action.setShortcut(QKeySequence.StandardKey.Save)
        self.save_action.setStatusTip("Save the sheets, plots and code in one project file")

        self.save_as_action = QAction("Save &As…", self)
        self.save_as_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.save_as_action.setStatusTip("Save the project to a new file")

        self.import_action = QAction("&Import as sheets…", self)
        self.import_action.setStatusTip("Add an Excel or CSV file to this project")

        self.export_action = QAction("&Export CSV…", self)
        self.export_action.setStatusTip("Save only the values of this sheet to a CSV file")

        self.python_action = QAction("&Python", self)
        self.python_action.setShortcut(QKeySequence("Ctrl+Shift+P"))
        self.python_action.setStatusTip("Run Python code on this sheet and its plots")

        self.quit_action = QAction("&Quit", self)
        self.quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        self.quit_action.setStatusTip("Close the application")


    def create_menus(self):
        self.file_menu = self.addMenu("&File")
        self.file_menu.addAction(self.new_action)
        self.file_menu.addAction(self.open_action)
        self.file_menu.addAction(self.save_action)
        self.file_menu.addAction(self.save_as_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.import_action)
        self.file_menu.addAction(self.export_action)
        self.file_menu.addSeparator()
        self.file_menu.addAction(self.quit_action)
        self.addAction(self.python_action)
        self.edit_menu = self.addMenu("&Edit")


    def show_edit_actions(self, actions):
        self.edit_menu.clear()
        self.edit_menu.addActions(actions)


    def connect_actions(self):
        self.new_action.triggered.connect(self.new_requested)
        self.open_action.triggered.connect(self.open_requested)
        self.save_action.triggered.connect(self.save_requested)
        self.save_as_action.triggered.connect(self.save_as_requested)
        self.import_action.triggered.connect(self.import_requested)
        self.export_action.triggered.connect(self.export_requested)
        self.python_action.triggered.connect(self.python_requested)
        self.quit_action.triggered.connect(self.quit_requested)
