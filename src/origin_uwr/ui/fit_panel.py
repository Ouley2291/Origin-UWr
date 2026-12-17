from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QPlainTextEdit,
    QPushButton,
)

from ..core import MODELS
from .theme import ERROR


class FitPanel(QGroupBox):
    fit_requested = Signal(str)

    def __init__(self, title="Fit", parent=None):
        super().__init__(title, parent)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    def create_widgets(self):
        self.model_combo = QComboBox()
        self.model_combo.addItems(MODELS.keys())
        self.fit_button = QPushButton("Fit")
        self.fit_button.setMinimumHeight(32)

        self.outdated_label = QLabel("Data changed, click Fit again")
        self.outdated_label.setStyleSheet(f"color: {ERROR};")
        self.outdated_label.hide()

        self.result_view = QPlainTextEdit()
        self.result_view.setReadOnly(True)
        self.result_view.setMinimumHeight(140)
        self.result_view.setPlaceholderText("Fit results will appear here")


    def create_layout(self):
        form = QFormLayout(self)
        form.addRow("Model:", self.model_combo)
        form.addRow(self.fit_button)
        form.addRow(QLabel("Results:"))
        form.addRow(self.outdated_label)
        form.addRow(self.result_view)


    def connect_signals(self):
        self.fit_button.clicked.connect(self.on_fit_clicked)


    def on_fit_clicked(self):
        self.fit_requested.emit(self.model_combo.currentText())


    def show_result(self, result):
        self.model_combo.setCurrentText(result.model.name)
        self.result_view.setPlainText(result.summary())
        self.set_outdated(False)


    def clear_result(self):
        self.result_view.clear()
        self.set_outdated(False)


    def set_outdated(self, outdated):
        self.outdated_label.setVisible(outdated)
