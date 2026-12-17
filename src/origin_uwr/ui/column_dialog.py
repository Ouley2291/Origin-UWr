from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
)

from .theme import ERROR, MUTED_TEXT

HELP = (
    "The name is used in plots, for example: U [V]\n"
    "The formula can use column letters and libraries: A * B or np.sqrt(A)\n"
    "Remove the formula to keep only the values."
)


class ColumnDialog(QDialog):
    def __init__(self, letter, title, formula, save, parent=None):
        super().__init__(parent)
        self.save = save
        self.setWindowTitle(f"Column {letter}")
        self.setMinimumWidth(440)

        self.create_widgets(title, formula)
        self.create_layout(letter)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)


    def create_widgets(self, title, formula):
        self.name_edit = QLineEdit(title)
        self.name_edit.selectAll()
        self.formula_edit = QLineEdit(formula)
        self.formula_edit.setObjectName("formulaEdit")

        self.help_label = QLabel(HELP)
        self.help_label.setStyleSheet(f"color: {MUTED_TEXT};")
        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(f"color: {ERROR};")
        self.error_label.hide()

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )


    def create_layout(self, letter):
        form = QFormLayout()
        form.addRow("Name:", self.name_edit)
        form.addRow(f"{letter} =", self.formula_edit)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self.help_label)
        layout.addWidget(self.error_label)
        layout.addWidget(self.buttons)


    def accept(self):
        try:
            self.save(self.name_edit.text(), self.formula_edit.text())
        except ValueError as error:
            self.error_label.setText(str(error))
            self.error_label.show()
            return
        super().accept()
