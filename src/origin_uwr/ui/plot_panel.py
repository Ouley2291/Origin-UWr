import numpy as np
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .fit_panel import FitPanel
from .plot_canvas import PLOT_STYLES, PlotCanvas


class PlotPanel(QWidget):
    plot_requested = Signal(int, int, object)
    fit_requested = Signal(int, int, object, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    def create_widgets(self):
        self.x_combo = QComboBox()
        self.y_combo = QComboBox()
        self.error_combo = QComboBox()
        self.style_combo = QComboBox()
        self.style_combo.addItems(PLOT_STYLES.keys())
        self.plot_button = QPushButton("Plot")

        self.fit_panel = FitPanel()
        self.canvas = PlotCanvas(self)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)


    def create_layout(self):
        controls = QHBoxLayout()
        controls.addWidget(self.create_plot_group(), stretch=1)
        controls.addWidget(self.fit_panel, stretch=1)

        main_layout = QVBoxLayout(self)
        main_layout.addLayout(controls)
        main_layout.addWidget(self.toolbar)
        main_layout.addWidget(self.canvas, stretch=1)


    def create_plot_group(self):
        group = QGroupBox("Plot")
        form = QFormLayout(group)
        form.addRow("X column:", self.x_combo)
        form.addRow("Y column:", self.y_combo)
        form.addRow("Y error:", self.error_combo)
        form.addRow("Style:", self.style_combo)
        form.addRow(self.plot_button)
        return group


    def connect_signals(self):
        self.plot_button.clicked.connect(self.on_plot_clicked)
        self.fit_panel.fit_requested.connect(self.on_fit_requested)


    def on_plot_clicked(self):
        self.plot_requested.emit(*self.selected_columns())


    def on_fit_requested(self, model_name):
        self.fit_requested.emit(*self.selected_columns(), model_name)


    def selected_columns(self):
        return (
            self.x_combo.currentIndex(),
            self.y_combo.currentIndex(),
            self.selected_error_column(),
        )


    def selected_error_column(self):
        index = self.error_combo.currentIndex()
        return index - 1 if index > 0 else None


    def set_columns(self, names):
        for combo in (self.x_combo, self.y_combo):
            combo.clear()
            combo.addItems(names)

        if len(names) > 1:
            self.y_combo.setCurrentIndex(1)

        self.error_combo.clear()
        self.error_combo.addItem("(none)")
        self.error_combo.addItems(names)


    def show_plot(self, data):
        self.canvas.plot(data, self.style_combo.currentText())


    def show_fit(self, data, result):
        self.show_plot(data)
        x_smooth = np.linspace(data.x.min(), data.x.max(), 500)
        self.canvas.add_curve(x_smooth, result.evaluate(x_smooth), result.model.name)
        self.fit_panel.show_result(result)


    def clear_plot(self):
        self.canvas.clear_plot()
        self.fit_panel.clear_result()
