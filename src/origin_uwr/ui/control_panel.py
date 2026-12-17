from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core import PLOT_STYLES, PlotSettings, Series
from .fit_panel import FitPanel
from .plot_style_dialog import PlotStyleDialog
from .plot_themes import BUILT_IN_THEMES, CUSTOM_THEME_NAME, DEFAULT_PLOT_THEME
from .uncertainty_input import UncertaintyInput


class ControlPanel(QWidget):
    plot_requested = Signal(object)
    add_requested = Signal(object)
    uncertainties_requested = Signal(object)
    range_requested = Signal()
    fit_requested = Signal(object, bool)
    remove_fit_requested = Signal()
    columns_chosen = Signal()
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
        self.uncertainty_button = QPushButton("Add uncertainties")
        self.uncertainty_button.setMinimumHeight(32)
        self.uncertainty_button.setToolTip(
            "Use these uncertainties for the data chosen in step 1.\n"
            "Choose None to remove them. An existing fit is calculated again."
        )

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

        self.add_button = QPushButton("Add to plot")
        self.add_button.setMinimumHeight(32)
        self.add_button.setToolTip("Show this data next to the data already plotted")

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
        form.addRow(self.uncertainty_button)
        return group


    def create_plot_group(self):
        group = QGroupBox("3. Plot")
        form = QFormLayout(group)
        form.addRow("Style:", self.style_combo)
        theme_row = QHBoxLayout()
        theme_row.addWidget(self.theme_combo, stretch=1)
        theme_row.addWidget(self.customize_button)
        form.addRow("Theme:", theme_row)
        buttons = QHBoxLayout()
        buttons.addWidget(self.plot_button, stretch=1)
        buttons.addWidget(self.add_button, stretch=1)
        form.addRow(buttons)
        return group


    def connect_signals(self):
        self.plot_button.clicked.connect(self.on_plot_clicked)
        self.add_button.clicked.connect(self.on_add_clicked)
        self.uncertainty_button.clicked.connect(self.on_uncertainties_clicked)
        self.x_error_input.submitted.connect(self.on_uncertainties_clicked)
        self.y_error_input.submitted.connect(self.on_uncertainties_clicked)
        self.fit_panel.range_requested.connect(self.range_requested)
        self.theme_combo.currentTextChanged.connect(self.on_theme_selected)
        self.customize_button.clicked.connect(self.customize_theme)
        self.fit_panel.fit_requested.connect(self.on_fit_requested)
        self.fit_panel.remove_requested.connect(self.remove_fit_requested)
        self.x_combo.activated.connect(self.columns_chosen)
        self.y_combo.activated.connect(self.columns_chosen)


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
        series = self.read_series("Plot")
        if series is not None:
            self.plot_requested.emit(PlotSettings((series,)))


    def on_add_clicked(self):
        series = self.read_series("Add to plot")
        if series is not None:
            self.add_requested.emit(series)


    def on_uncertainties_clicked(self):
        series = self.read_series("Uncertainties")
        if series is not None:
            self.uncertainties_requested.emit(series)


    def read_series(self, title):
        try:
            return self.series()
        except ValueError as error:
            QMessageBox.warning(self, title, str(error))
            return None


    def on_fit_requested(self):
        try:
            series = replace(self.series(), fit=self.fit_panel.fit_settings())
        except ValueError as error:
            QMessageBox.warning(self, "Fit", str(error))
            return
        self.fit_requested.emit(series, self.fit_panel.residuals_check.isChecked())


    def columns(self):
        return self.x_combo.currentIndex(), self.y_combo.currentIndex()


    def series(self):
        return Series(
            x_column=self.x_combo.currentIndex(),
            y_column=self.y_combo.currentIndex(),
            x_error=self.read_uncertainty(self.x_error_input),
            y_error=self.read_uncertainty(self.y_error_input),
            style=self.style_combo.currentText(),
        )


    def read_uncertainty(self, widget):
        uncertainty = widget.uncertainty()
        if uncertainty is not None and uncertainty.column in self.columns():
            raise ValueError(
                f"Δ{widget.axis} uses column '{widget.column_combo.currentText()}', "
                "which is the plotted data itself. "
                "Choose the column with uncertainties or use Value."
            )
        return uncertainty


    def show_uncertainty_button(self, has_uncertainties):
        action = "Update" if has_uncertainties else "Add"
        self.uncertainty_button.setText(f"{action} uncertainties")


    def apply_series(self, series):
        for combo, column in (
            (self.x_combo, series.x_column),
            (self.y_combo, series.y_column),
        ):
            if column < combo.count():
                combo.setCurrentIndex(column)

        self.x_error_input.set_uncertainty(series.x_error)
        self.y_error_input.set_uncertainty(series.y_error)
        self.show_uncertainty_button(series.has_uncertainties)
        self.style_combo.setCurrentText(series.style)
        self.fit_panel.show_fit_settings(series.fit)


    def show_new_series(self):
        self.show_uncertainty_button(False)
        self.fit_panel.show_fit_settings(None)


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


    def show_fit_results(self, text, residuals=False):
        self.fit_panel.show_results(text, residuals)


    def set_fit_outdated(self, outdated):
        self.fit_panel.set_outdated(outdated)


    def clear_result(self):
        self.fit_panel.clear_result()
