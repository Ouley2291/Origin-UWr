from dataclasses import dataclass

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core import Uncertainty
from .fit_panel import FitPanel
from .plot_canvas import PLOT_STYLES
from .plot_themes import DEFAULT_PLOT_THEME, PLOT_THEMES
from .uncertainty_input import UncertaintyInput


@dataclass
class PlotSettings:
    x_column: int
    y_column: int
    x_error: Uncertainty | None
    y_error: Uncertainty | None
    style: str


class ControlPanel(QWidget):
    plot_requested = Signal(object)
    fit_requested = Signal(object, str)
    plot_theme_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    def create_widgets(self):
        self.x_combo = QComboBox()
        self.y_combo = QComboBox()

        self.x_error_input = UncertaintyInput("X")
        self.y_error_input = UncertaintyInput("Y")

        self.style_combo = QComboBox()
        self.style_combo.addItems(PLOT_STYLES.keys())
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(PLOT_THEMES.keys())
        self.theme_combo.setCurrentText(DEFAULT_PLOT_THEME)
        self.theme_combo.setToolTip(
            "App: plot matches the application colors\n"
            "White (report): black on white, ready for printing"
        )
        self.plot_button = QPushButton("Plot")
        self.plot_button.setMinimumHeight(32)

        self.fit_panel = FitPanel("4. Fit")


    def create_layout(self):
        layout = QVBoxLayout(self)
        layout.addWidget(self.create_data_group())
        layout.addWidget(self.create_uncertainty_group())
        layout.addWidget(self.create_plot_group())
        layout.addWidget(self.fit_panel, stretch=1)


    def create_data_group(self):
        group = QGroupBox("1. Data")
        form = QFormLayout(group)
        form.addRow("X:", self.x_combo)
        form.addRow("Y:", self.y_combo)
        return group


    def create_uncertainty_group(self):
        group = QGroupBox("2. Uncertainties")
        form = QFormLayout(group)
        form.addRow("ΔX:", self.x_error_input)
        form.addRow("ΔY:", self.y_error_input)
        return group


    def create_plot_group(self):
        group = QGroupBox("3. Plot")
        form = QFormLayout(group)
        form.addRow("Style:", self.style_combo)
        form.addRow("Theme:", self.theme_combo)
        form.addRow(self.plot_button)
        return group


    def connect_signals(self):
        self.plot_button.clicked.connect(self.on_plot_clicked)
        self.theme_combo.currentTextChanged.connect(self.plot_theme_changed)
        self.fit_panel.fit_requested.connect(self.on_fit_requested)


    def on_plot_clicked(self):
        self.plot_requested.emit(self.settings())


    def on_fit_requested(self, model_name):
        self.fit_requested.emit(self.settings(), model_name)


    def settings(self):
        return PlotSettings(
            x_column=self.x_combo.currentIndex(),
            y_column=self.y_combo.currentIndex(),
            x_error=self.x_error_input.uncertainty(),
            y_error=self.y_error_input.uncertainty(),
            style=self.style_combo.currentText(),
        )


    def set_columns(self, names):
        for combo in (self.x_combo, self.y_combo):
            combo.clear()
            combo.addItems(names)

        if len(names) > 1:
            self.y_combo.setCurrentIndex(1)

        self.x_error_input.set_columns(names)
        self.y_error_input.set_columns(names)


    def show_fit_result(self, result):
        self.fit_panel.show_result(result)


    def clear_result(self):
        self.fit_panel.clear_result()
