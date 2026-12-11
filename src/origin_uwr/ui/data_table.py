from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QTableWidget, QTableWidgetItem

DEFAULT_ROWS = 100
DEFAULT_COLUMNS = 52

from ..core import Dataset, column_letter


class DataTable(QTableWidget):
    def __init__(self, rows=DEFAULT_ROWS, columns=DEFAULT_COLUMNS, parent=None):
        super().__init__(parent)
        self.default_rows = rows
        self.default_columns = columns
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.reset_table()


    def reset_table(self):
        self.show_dataset(Dataset())


    def show_dataset(self, dataset):
        self.clear()
        self.setRowCount(max(self.default_rows, dataset.row_count))
        self.setColumnCount(max(self.default_columns, dataset.column_count))
        self.column_titles = [
            dataset.column_title(i) for i in range(dataset.column_count)
        ]
        self.update_headers()
        self.fill_cells(dataset.rows)
        self.fit_column_widths()


    def fit_column_widths(self):
        self.resizeColumnsToContents()
        minimum = self.horizontalHeader().defaultSectionSize()
        for column in range(self.columnCount()):
            if self.columnWidth(column) < minimum:
                self.setColumnWidth(column, minimum)


    def update_headers(self):
        labels = [self.header_label(i) for i in range(self.columnCount())]
        self.setHorizontalHeaderLabels(labels)


    def header_label(self, index):
        title = self.column_title(index)
        letter = column_letter(index)
        return f"{letter}\n{title}" if title else letter


    def column_title(self, index):
        if index < len(self.column_titles):
            return self.column_titles[index]
        return ""


    def fill_cells(self, rows):
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                self.setItem(row_index, column_index, QTableWidgetItem(value))


    def column_names(self):
        return [
            self.column_title(i) or column_letter(i) for i in range(self.columnCount())
        ]


    def to_dataset(self, delimiter=","):
        rows = [
            [self.cell_text(row, column) for column in range(self.columnCount())]
            for row in range(self.rowCount())
        ]
        titles = [self.column_title(i) for i in range(self.columnCount())]
        return Dataset(header=titles, rows=rows, delimiter=delimiter)


    def cell_text(self, row, column):
        item = self.item(row, column)
        return item.text() if item else ""


    def keyPressEvent(self, event):
        clear_keys = (Qt.Key.Key_Delete, Qt.Key.Key_Backspace)
        is_editing = self.state() == QAbstractItemView.State.EditingState

        if event.key() in clear_keys and not is_editing:
            self.clear_selected_cells()
            if event.key() == Qt.Key.Key_Backspace:
                self.edit(self.currentIndex())
            return

        super().keyPressEvent(event)


    def clear_selected_cells(self):
        for item in self.selectedItems():
            item.setText("")
