from dataclasses import dataclass

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core import Uncertainty
from .fit_panel import FitPanel
from .plot_canvas import PLOT_STYLES
from .plot_style_dialog import PlotStyleDialog
from .plot_themes import BUILT_IN_THEMES, CUSTOM_THEME_NAME, DEFAULT_PLOT_THEME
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
    plot_theme_changed = Signal(object)

    def __init__(self, theme_library, parent=None):
        super().__init__(parent)
        self.theme_library = theme_library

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
        self.theme_combo.addItems(self.theme_library.themes().keys())
        self.theme_combo.setCurrentText(DEFAULT_PLOT_THEME)
        self.theme_combo.setToolTip(
            "App: plot matches the application colors\n"
            "White (report): black on white, ready for printing\n"
            "Dark: neutral dark background\n"
            "Custom: your own style, edit it with Customize…"
        )
        self.customize_button = QPushButton("Customize…")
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
        theme_row = QHBoxLayout()
        theme_row.addWidget(self.theme_combo, stretch=1)
        theme_row.addWidget(self.customize_button)
        form.addRow("Theme:", theme_row)
        form.addRow(self.plot_button)
        return group


    def connect_signals(self):
        self.plot_button.clicked.connect(self.on_plot_clicked)
        self.theme_combo.currentTextChanged.connect(self.on_theme_selected)
        self.customize_button.clicked.connect(self.customize_theme)
        self.fit_panel.fit_requested.connect(self.on_fit_requested)


    def current_theme(self):
        return self.theme_library.get(self.theme_combo.currentText())


    def on_theme_selected(self, name):
        self.plot_theme_changed.emit(self.theme_library.get(name))


    def customize_theme(self):
        original = self.current_theme()
        dialog = PlotStyleDialog(original, BUILT_IN_THEMES, self)
        dialog.preview_changed.connect(self.plot_theme_changed)

        if not dialog.exec():
            self.plot_theme_changed.emit(original)
            return

        self.theme_library.set_custom(dialog.theme())
        if self.theme_combo.currentText() == CUSTOM_THEME_NAME:
            self.plot_theme_changed.emit(self.theme_library.custom)
        else:
            self.theme_combo.setCurrentText(CUSTOM_THEME_NAME)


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


    def apply_settings(self, settings):
        for combo, column in (
            (self.x_combo, settings.x_column),
            (self.y_combo, settings.y_column),
        ):
            if column < combo.count():
                combo.setCurrentIndex(column)

        self.x_error_input.set_uncertainty(settings.x_error)
        self.y_error_input.set_uncertainty(settings.y_error)
        self.style_combo.setCurrentText(settings.style)


    def show_theme(self, name):
        with QSignalBlocker(self.theme_combo):
            self.theme_combo.setCurrentText(name)


    def select_theme(self, name):
        self.theme_combo.setCurrentText(name)


    def set_columns(self, names):
        for combo in (self.x_combo, self.y_combo):
            combo.clear()
            combo.addItems(names)

        if len(names) > 1:
            self.y_combo.setCurrentIndex(1)

        self.x_error_input.set_columns(names)
        self.y_error_input.set_columns(names)


    def rename_column(self, column, name):
        self.x_combo.setItemText(column, name)
        self.y_combo.setItemText(column, name)
        self.x_error_input.rename_column(column, name)
        self.y_error_input.rename_column(column, name)


    def show_fit_result(self, result):
        self.fit_panel.show_result(result)


    def set_fit_outdated(self, outdated):
        self.fit_panel.set_outdated(outdated)


    def clear_result(self):
        self.fit_panel.clear_result()
