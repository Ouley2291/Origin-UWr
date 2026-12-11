from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .plot_canvas import PLOT_STYLES, PlotCanvas


class PlotPanel(QWidget):
    plot_requested = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    def create_widgets(self):
        self.x_combo = QComboBox()
        self.y_combo = QComboBox()
        self.style_combo = QComboBox()
        self.style_combo.addItems(PLOT_STYLES.keys())
        self.plot_button = QPushButton("Plot")

        self.canvas = PlotCanvas(self)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)


    def create_layout(self):
        form = QFormLayout()
        form.addRow("X column:", self.x_combo)
        form.addRow("Y column:", self.y_combo)
        form.addRow("Style:", self.style_combo)

        main_layout = QVBoxLayout(self)
        main_layout.addLayout(form)
        main_layout.addWidget(self.plot_button)
        main_layout.addWidget(self.toolbar)
        main_layout.addWidget(self.canvas, stretch=1)


    def connect_signals(self):
        self.plot_button.clicked.connect(self.on_plot_clicked)


    def on_plot_clicked(self):
        self.plot_requested.emit(
            self.x_combo.currentIndex(), self.y_combo.currentIndex()
        )


    def set_columns(self, names):
        for combo in (self.x_combo, self.y_combo):
            combo.clear()
            combo.addItems(names)

        if len(names) > 1:
            self.y_combo.setCurrentIndex(1)


    def show_plot(self, x, y, x_label, y_label):
        style = self.style_combo.currentText()
        self.canvas.plot(x, y, x_label, y_label, style)


    def clear_plot(self):
        self.canvas.clear_plot()
