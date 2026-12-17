from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QMessageBox, QWidget

from ..core import FormulaError, cell_key, column_letter

NAME_WIDTH = 70


class FormulaBar(QWidget):
    def __init__(self, table, parent=None):
        super().__init__(parent)
        self.table = table

        self.create_widgets()
        self.create_layout()
        self.connect_signals()
        self.show_current_cell()


    def create_widgets(self):
        self.name_label = QLabel()
        self.name_label.setMinimumWidth(NAME_WIDTH)
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.edit = QLineEdit()
        self.edit.setObjectName("formulaEdit")
        self.edit.setPlaceholderText("Value or Python code, e.g. A[0] * B[0] or math.sqrt(4)")
        self.edit.setToolTip(
            "A[0] * B[0] or math.sqrt(4)   calculate this cell\n"
            "A[2] = 5   change another cell\n"
            "C = A * B   calculate a whole column\n"
            "Click a cell while typing after = to insert it"
        )


    def create_layout(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.addWidget(self.name_label)
        layout.addWidget(self.edit, stretch=1)


    def connect_signals(self):
        self.edit.returnPressed.connect(self.commit)
        self.edit.installEventFilter(self)
        self.table.viewport().installEventFilter(self)
        self.table.currentCellChanged.connect(self.show_current_cell)
        self.table.data_changed.connect(self.show_current_cell)
        self.table.table_replaced.connect(self.show_current_cell)


    def show_current_cell(self, *args):
        row = self.table.currentRow()
        column = self.table.currentColumn()
        has_cell = row >= 0 and column >= 0
        self.edit.setEnabled(has_cell)
        self.name_label.setText(
            cell_key(column_letter(column), row) if has_cell else ""
        )
        self.edit.setText(self.table.entry_text(row, column) if has_cell else "")


    def commit(self):
        row = self.table.currentRow()
        column = self.table.currentColumn()
        text = self.edit.text()
        shown_text = self.table.entry_text(row, column)
        if self.table.is_new_entry(row, column, text, shown_text):
            try:
                self.table.enter_text(row, column, text)
            except FormulaError as error:
                QMessageBox.warning(self, "Formula", str(error))
                self.edit.setFocus()
                return
        self.table.setCurrentCell(row, column)
        self.show_current_cell()
        self.table.setFocus()


    def eventFilter(self, watched, event):
        if watched is self.edit:
            return self.filter_edit_event(event)
        if event.type() == QEvent.Type.MouseButtonPress and self.is_picking_cells():
            return self.insert_clicked_cell(event)
        return super().eventFilter(watched, event)


    def filter_edit_event(self, event):
        is_escape = (
            event.type() == QEvent.Type.KeyPress and event.key() == Qt.Key.Key_Escape
        )
        if is_escape:
            self.show_current_cell()
            self.table.setFocus()
        return is_escape


    def is_picking_cells(self):
        return self.edit.isModified() and "=" in self.edit.text()


    def insert_clicked_cell(self, event):
        index = self.table.indexAt(event.position().toPoint())
        if event.button() != Qt.MouseButton.LeftButton or not index.isValid():
            return False
        self.edit.insert(cell_key(column_letter(index.column()), index.row()))
        self.edit.setFocus()
        return True
