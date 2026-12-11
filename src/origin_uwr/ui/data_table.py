from PySide6.QtCore import Qt
from PySide6.QtWidgets import QAbstractItemView, QTableWidget, QTableWidgetItem

from ..core import Dataset, column_letter


class DataTable(QTableWidget):
    def __init__(self, rows=100, columns=10, parent=None):
        super().__init__(parent)
        self.default_rows = rows
        self.default_columns = columns
        self.reset_table()


    def reset_table(self):
        self.clear()
        self.setRowCount(self.default_rows)
        self.setColumnCount(self.default_columns)
        self.set_default_headers()


    def set_default_headers(self):
        labels = [column_letter(i) for i in range(self.columnCount())]
        self.setHorizontalHeaderLabels(labels)


    def show_dataset(self, dataset):
        self.clear()
        self.setRowCount(dataset.row_count)
        self.setColumnCount(dataset.column_count)
        self.setHorizontalHeaderLabels(dataset.column_names())
        self.fill_cells(dataset.rows)
        self.resizeColumnsToContents()


    def fill_cells(self, rows):
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                self.setItem(row_index, column_index, QTableWidgetItem(value))


    def column_names(self):
        return [
            self.horizontalHeaderItem(i).text() for i in range(self.columnCount())
        ]


    def to_dataset(self):
        rows = [
            [self.cell_text(row, column) for column in range(self.columnCount())]
            for row in range(self.rowCount())
        ]
        return Dataset(header=self.column_names(), rows=rows)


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
