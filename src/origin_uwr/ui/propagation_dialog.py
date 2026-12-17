from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from ..core import (
    Dataset,
    FormulaError,
    column_index,
    column_letter,
    measured_columns,
    propagation_formula,
)
from .theme import ERROR, MUTED_TEXT
from .uncertainty_input import UncertaintyInput

HELP = (
    "Give the uncertainties of the measured columns. "
    "The result is saved as a normal formula, so it follows the table."
)


class PropagationDialog(QDialog):
    def __init__(self, table, parent=None):
        super().__init__(parent)
        self.table = table
        self.inputs = {}
        self.setWindowTitle("Propagate uncertainty")
        self.setMinimumWidth(480)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()
        self.show_inputs()


    def create_widgets(self):
        names = self.table.column_names()
        self.column_combo = QComboBox()
        for name in self.calculated_columns():
            index = column_index(name)
            title = self.table.column_title(index)
            label = f"{name}: {title}" if title else name
            self.column_combo.addItem(f"{label} = {self.table.formulas[name]}", name)
        self.column_combo.setCurrentIndex(
            max(self.column_combo.findData(self.current_column()), 0)
        )

        self.target_combo = QComboBox()
        self.target_combo.addItems(
            [
                letter if name == letter else f"{letter}: {name}"
                for letter, name in zip(
                    map(column_letter, range(len(names))), names, strict=True
                )
            ]
        )
        self.target_combo.setCurrentIndex(self.first_empty_column())

        self.help_label = QLabel(HELP)
        self.help_label.setWordWrap(True)
        self.help_label.setStyleSheet(f"color: {MUTED_TEXT};")
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(f"color: {ERROR};")
        self.error_label.hide()
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )


    def create_layout(self):
        self.input_form = QFormLayout()
        target_form = QFormLayout()
        target_form.addRow("Save in:", self.target_combo)

        layout = QVBoxLayout(self)
        layout.addWidget(self.help_label)
        layout.addWidget(self.column_combo)
        layout.addLayout(self.input_form)
        layout.addLayout(target_form)
        layout.addWidget(self.error_label)
        layout.addWidget(self.buttons)


    def connect_signals(self):
        self.column_combo.currentIndexChanged.connect(self.show_inputs)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)


    def calculated_columns(self):
        return [
            column_letter(index)
            for index in range(self.table.columnCount())
            if column_letter(index) in self.table.formulas
        ]


    def current_column(self):
        return column_letter(max(self.table.currentColumn(), 0))


    def first_empty_column(self):
        last = 0
        for index in range(self.table.columnCount()):
            if (
                column_letter(index) in self.table.formulas
                or self.table.column_title(index)
                or any(self.table.column_texts(index))
            ):
                last = index + 1
        return min(last, self.table.columnCount() - 1)


    def show_inputs(self, *args):
        while self.input_form.rowCount():
            self.input_form.removeRow(0)
        self.inputs = {}
        name = self.column_combo.currentData()
        if name is None:
            return
        titles = self.table.column_names()
        for column in measured_columns(name, self.table.formulas):
            widget = UncertaintyInput(column)
            widget.set_columns(titles)
            self.inputs[column] = widget
            title = titles[column_index(column)]
            label = column if title == column else f"{column}: {title}"
            self.input_form.addRow(f"Δ {label}", widget)


    def accept(self):
        name = self.column_combo.currentData()
        errors = {
            column: Dataset.error_source(widget.uncertainty())
            for column, widget in self.inputs.items()
        }
        target = self.target_combo.currentIndex()
        try:
            formula = propagation_formula(name, self.table.formulas, errors)
            self.table.write_uncertainty(name, target, formula)
        except FormulaError as error:
            self.error_label.setText(str(error))
            self.error_label.show()
            return
        super().accept()
