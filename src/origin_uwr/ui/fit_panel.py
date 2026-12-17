import math

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
)

from ..core import MODELS, FitSettings, find_model, number_text, parse_number
from .theme import ERROR

CUSTOM_MODEL = "Custom…"


class FitPanel(QGroupBox):
    fit_requested = Signal()
    remove_requested = Signal()
    range_requested = Signal()

    def __init__(self, title="Fit", parent=None):
        super().__init__(title, parent)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    def create_widgets(self):
        self.model_combo = QComboBox()
        self.model_combo.addItems([*MODELS.keys(), CUSTOM_MODEL])
        self.custom_edit = QLineEdit()
        self.custom_edit.setObjectName("formulaEdit")
        self.custom_edit.setPlaceholderText("a * exp(-x / t) + c")
        self.custom_edit.setToolTip(
            "Write any formula with x. Every other name is a parameter to find.\n"
            "Ready to use: exp, log, sqrt, sin, cos, tan, pi and the np library"
        )
        self.create_range_widgets()
        self.residuals_check = QCheckBox("Show residuals")
        self.residuals_check.setToolTip(
            "Draw the difference between the data and the fit under the plot.\n"
            "A good model leaves random points around zero."
        )
        self.fit_button = QPushButton("Fit")
        self.fit_button.setMinimumHeight(32)
        self.fit_button.setToolTip(
            "Fit the data chosen in step 1. Every data series can have its own fit."
        )
        self.remove_button = QPushButton("Remove fit")
        self.remove_button.setMinimumHeight(32)
        self.remove_button.setToolTip("Remove the fit of the data chosen in step 1")
        self.remove_button.setEnabled(False)

        self.outdated_label = QLabel("Data changed, click Fit again")
        self.outdated_label.setStyleSheet(f"color: {ERROR};")
        self.outdated_label.hide()

        self.result_view = QPlainTextEdit()
        self.result_view.setReadOnly(True)
        self.result_view.setMinimumHeight(140)
        self.result_view.setPlaceholderText("Fit results will appear here")


    def create_range_widgets(self):
        self.from_edit = QLineEdit()
        self.from_edit.setPlaceholderText("from")
        self.to_edit = QLineEdit()
        self.to_edit.setPlaceholderText("to")
        for edit in (self.from_edit, self.to_edit):
            edit.setToolTip("Fit only the points in this range, empty means all")
        self.pick_button = QPushButton("Pick")
        self.pick_button.setToolTip("Drag across the plot to choose the range")


    def create_layout(self):
        self.form = form = QFormLayout(self)
        form.addRow("Model:", self.model_combo)
        form.addRow("y =", self.custom_edit)
        form.setRowVisible(self.custom_edit, False)
        range_row = QHBoxLayout()
        range_row.addWidget(self.from_edit)
        range_row.addWidget(self.to_edit)
        range_row.addWidget(self.pick_button)
        form.addRow("X range:", range_row)
        form.addRow(self.residuals_check)
        buttons = QHBoxLayout()
        buttons.addWidget(self.fit_button, stretch=1)
        buttons.addWidget(self.remove_button, stretch=1)
        form.addRow(buttons)
        form.addRow(QLabel("Results:"))
        form.addRow(self.outdated_label)
        form.addRow(self.result_view)


    def connect_signals(self):
        self.fit_button.clicked.connect(self.fit_requested)
        self.remove_button.clicked.connect(self.remove_requested)
        self.custom_edit.returnPressed.connect(self.fit_requested)
        self.pick_button.clicked.connect(self.range_requested)
        self.model_combo.currentTextChanged.connect(self.on_model_selected)


    def on_model_selected(self, name):
        self.form.setRowVisible(self.custom_edit, name == CUSTOM_MODEL)


    def model_name(self):
        name = self.model_combo.currentText()
        return self.custom_edit.text() if name == CUSTOM_MODEL else name


    def select_model(self, name):
        if name in MODELS:
            self.model_combo.setCurrentText(name)
        else:
            self.model_combo.setCurrentText(CUSTOM_MODEL)
            self.custom_edit.setText(name)


    def fit_settings(self):
        return FitSettings(find_model(self.model_name()).name, self.x_range())


    def show_fit_settings(self, fit):
        if fit is None:
            self.remove_button.setEnabled(False)
            return
        self.remove_button.setEnabled(True)
        self.select_model(fit.model)
        self.show_range(fit.x_range)


    def x_range(self):
        low, high = self.read_limit(self.from_edit), self.read_limit(self.to_edit)
        if low is None and high is None:
            return None
        if low is not None and high is not None and low > high:
            low, high = high, low
        return low, high


    @staticmethod
    def read_limit(edit):
        text = edit.text().strip()
        if not text:
            return None
        value = parse_number(text)
        if math.isnan(value):
            raise ValueError(f"'{text}' is not a number, correct the X range")
        return value


    def show_range(self, x_range):
        for edit, value in zip(
            (self.from_edit, self.to_edit), x_range or (None, None), strict=True
        ):
            edit.setText("" if value is None else number_text(value))


    def show_results(self, text, residuals=False):
        self.residuals_check.setChecked(residuals)
        self.result_view.setPlainText(text)
        self.set_outdated(False)


    def clear_result(self):
        self.result_view.clear()
        self.set_outdated(False)


    def set_outdated(self, outdated):
        self.outdated_label.setVisible(outdated)
