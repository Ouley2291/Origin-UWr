from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QStackedWidget,
    QWidget,
)

from ..core import Uncertainty, parse_number

NONE, FROM_COLUMN, CONSTANT = range(3)


class UncertaintyInput(QWidget):
    submitted = Signal()

    def __init__(self, axis, parent=None):
        super().__init__(parent)
        self.axis = axis

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    def create_widgets(self):
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["None", "Column", "Value"])
        self.mode_combo.setToolTip(
            f"None: no {self.axis} uncertainty\n"
            f"Column: a different uncertainty for each point, read from a column\n"
            f"Value: the same uncertainty for every point"
        )

        self.column_combo = QComboBox()
        self.column_combo.setPlaceholderText("Choose a column")
        self.column_combo.setToolTip(f"Column with {self.axis} uncertainties")

        self.value_edit = QLineEdit()
        self.value_edit.setPlaceholderText("e.g. 0.05")
        self.value_edit.setToolTip(f"{self.axis} uncertainty for every point")

        self.stack = QStackedWidget()
        self.stack.addWidget(QWidget())
        self.stack.addWidget(self.column_combo)
        self.stack.addWidget(self.value_edit)


    def create_layout(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.mode_combo)
        layout.addWidget(self.stack, stretch=1)


    def connect_signals(self):
        self.mode_combo.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.value_edit.returnPressed.connect(self.submitted)


    def set_columns(self, names):
        selected = self.column_combo.currentIndex()
        self.column_combo.clear()
        self.column_combo.addItems(names)
        self.column_combo.setCurrentIndex(selected if selected < len(names) else -1)


    def rename_column(self, column, name):
        self.column_combo.setItemText(column, name)


    def set_uncertainty(self, uncertainty):
        if uncertainty is None:
            self.mode_combo.setCurrentIndex(NONE)
        elif uncertainty.column is not None:
            self.mode_combo.setCurrentIndex(FROM_COLUMN)
            if uncertainty.column < self.column_combo.count():
                self.column_combo.setCurrentIndex(uncertainty.column)
        else:
            self.mode_combo.setCurrentIndex(CONSTANT)
            self.value_edit.setText(str(uncertainty.value))


    def uncertainty(self):
        mode = self.mode_combo.currentIndex()
        if mode == FROM_COLUMN:
            if self.column_combo.currentIndex() < 0:
                raise ValueError(f"Choose the column with {self.axis} uncertainties")
            return Uncertainty.from_column(self.column_combo.currentIndex())
        if mode == CONSTANT:
            return Uncertainty.constant(parse_number(self.value_edit.text()))
        return None
