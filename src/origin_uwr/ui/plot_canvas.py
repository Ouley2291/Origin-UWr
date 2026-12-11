from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

PLOT_STYLES = {
    "Line": {"linestyle": "-", "marker": ""},
    "Scatter": {"linestyle": "", "marker": "o"},
    "Line + markers": {"linestyle": "-", "marker": "o"},
}


class PlotCanvas(FigureCanvasQTAgg):
    def __init__(self, parent=None):
        self.figure = Figure(layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)
        self.axes = self.figure.add_subplot()
        self.clear_plot()


    def clear_plot(self):
        self.axes.clear()
        self.axes.grid(True, alpha=0.3)
        self.draw_idle()


    def plot(self, x, y, x_label, y_label, style="Line"):
        self.axes.clear()
        self.axes.plot(x, y, markersize=4, label="Data", **PLOT_STYLES[style])
        self.axes.set_xlabel(x_label)
        self.axes.set_ylabel(y_label)
        self.axes.set_title(f"{y_label} vs {x_label}")
        self.axes.grid(True, alpha=0.3)
        self.draw_idle()


    def add_curve(self, x, y, label):
        self.axes.plot(x, y, linestyle="-", linewidth=2, label=label)
        self.axes.legend()
        self.draw_idle()
