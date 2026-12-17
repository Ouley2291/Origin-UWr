from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtWidgets import (
    QInputDialog,
    QLineEdit,
    QMenu,
    QMessageBox,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core import Sheet, unique_name
from .data_table import DataTable
from .formula_bar import FormulaBar
from .icons import load_icon


class SheetPage(QWidget):
    def __init__(self, sheet, parent=None):
        super().__init__(parent)
        self.script = sheet.script
        self.delimiter = sheet.dataset.delimiter
        self.table = DataTable()
        self.table.show_dataset(sheet.dataset, sheet.formulas)
        self.formula_bar = FormulaBar(self.table)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.formula_bar)
        layout.addWidget(self.table, stretch=1)


    @property
    def is_empty(self):
        dataset = self.table.to_dataset().trimmed()
        is_blank = not dataset.rows and not dataset.header
        return is_blank and not self.table.formulas and not self.script.strip()


    def to_sheet(self, name):
        return Sheet(
            name=name,
            dataset=self.table.to_dataset(self.delimiter).trimmed(),
            formulas=self.table.formulas,
            script=self.script,
        )


class SheetTabs(QTabWidget):
    sheet_added = Signal(object)
    sheet_selected = Signal()
    sheet_closing = Signal(object)
    sheets_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTabPosition(QTabWidget.TabPosition.South)
        self.setDocumentMode(True)
        self.setMovable(True)

        self.create_add_button()
        self.add_page(Sheet())
        self.connect_signals()


    def create_add_button(self):
        self.add_button = QToolButton()
        self.add_button.setObjectName("plotAreaButton")
        self.add_button.setIcon(load_icon("plus"))
        self.add_button.setToolTip("New sheet")
        self.setCornerWidget(self.add_button)


    def connect_signals(self):
        self.add_button.clicked.connect(self.add_empty_sheet)
        self.currentChanged.connect(self.sheet_selected)
        self.tabBarDoubleClicked.connect(self.rename_sheet)
        self.tabBar().tabMoved.connect(self.sheets_changed)
        self.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabBar().customContextMenuRequested.connect(self.show_menu)


    @property
    def page(self):
        return self.currentWidget()


    def pages(self):
        return [self.widget(index) for index in range(self.count())]


    def tables(self):
        return [page.table for page in self.pages()]


    def names(self):
        return [self.tabText(index) for index in range(self.count())]


    def current_name(self):
        return self.tabText(self.currentIndex())


    def find_page(self, table):
        for page in self.pages():
            if page.table is table:
                return page
        return None


    def add_page(self, sheet):
        page = SheetPage(sheet)
        index = self.addTab(page, unique_name(sheet.name, self.names()))
        self.setTabToolTip(index, "Double-click to rename, right-click to delete")
        return page


    def add_sheets(self, sheets):
        for sheet in sheets:
            page = self.add_page(sheet)
            self.sheet_added.emit(page)
            self.setCurrentWidget(page)
        self.sheets_changed.emit()


    def add_empty_sheet(self):
        number = 1
        while f"Sheet{number}" in self.names():
            number += 1
        self.add_sheets([Sheet(f"Sheet{number}")])


    def replace_sheets(self, sheets):
        old_pages = self.pages()
        with QSignalBlocker(self):
            self.clear()
            for sheet in sheets:
                self.add_page(sheet)
        for page in self.pages():
            self.sheet_added.emit(page)
        for page in old_pages:
            page.deleteLater()


    def show_menu(self, position):
        index = self.tabBar().tabAt(position)
        if index < 0:
            return
        menu = QMenu(self)
        menu.addAction("Rename…", lambda: self.rename_sheet(index))
        delete_action = menu.addAction("Delete", lambda: self.delete_sheet(index))
        delete_action.setEnabled(self.count() > 1)
        menu.exec(self.tabBar().mapToGlobal(position))
        menu.deleteLater()


    def rename_sheet(self, index):
        if index < 0:
            return
        old_name = self.tabText(index)
        name, accepted = QInputDialog.getText(
            self, "Rename sheet", "Sheet name:", QLineEdit.EchoMode.Normal, old_name
        )
        name = name.strip()
        if not accepted or not name or name == old_name:
            return
        self.setTabText(index, unique_name(name, self.names()))
        self.sheets_changed.emit()


    def delete_sheet(self, index):
        page = self.widget(index)
        if self.count() < 2 or not self.confirm_delete(page, self.tabText(index)):
            return
        if page is self.page:
            self.setCurrentIndex(index - 1 if index else 1)
        self.sheet_closing.emit(page)
        self.removeTab(index)
        page.deleteLater()
        self.sheets_changed.emit()


    def confirm_delete(self, page, name):
        if page.is_empty:
            return True
        answer = QMessageBox.question(
            self,
            "Delete sheet",
            f"Delete '{name}' with its data, code and plots? This cannot be undone.",
        )
        return answer == QMessageBox.StandardButton.Yes
