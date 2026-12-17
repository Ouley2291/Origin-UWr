import numpy as np
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .plot_canvas import PlotCanvas
from .plot_toolbar import PlotToolbar


class PlotPanel(QWidget):
    def __init__(self, theme_library, parent=None):
        super().__init__(parent)

        self.settings = None
        self.fit_result = None
        self.canvas = PlotCanvas(self)
        self.toolbar = PlotToolbar(self.canvas, self, theme_library)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, stretch=1)


    @property
    def is_empty(self):
        return self.canvas.data is None


    @property
    def plot_theme(self):
        return self.canvas.plot_theme


    def show_plot(self, data, settings):
        self.settings = settings
        self.fit_result = None
        self.canvas.plot(data, settings.style)


    def show_fit(self, data, result, settings):
        self.show_plot(data, settings)
        self.fit_result = result
        x_smooth = np.linspace(data.x.min(), data.x.max(), 500)
        self.canvas.add_curve(x_smooth, result.evaluate(x_smooth), result.model.name)


    def set_plot_theme(self, theme):
        self.canvas.set_plot_theme(theme)
