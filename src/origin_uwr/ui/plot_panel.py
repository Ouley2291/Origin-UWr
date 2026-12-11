import numpy as np
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .plot_canvas import PlotCanvas


class PlotPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.canvas = PlotCanvas(self)
        self.toolbar = NavigationToolbar2QT(self.canvas, self)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, stretch=1)


    def show_plot(self, data, style):
        self.canvas.plot(data, style)


    def show_fit(self, data, result, style):
        self.show_plot(data, style)
        x_smooth = np.linspace(data.x.min(), data.x.max(), 500)
        self.canvas.add_curve(x_smooth, result.evaluate(x_smooth), result.model.name)


    def clear_plot(self):
        self.canvas.clear_plot()
