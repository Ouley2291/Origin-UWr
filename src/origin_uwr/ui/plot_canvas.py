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


    def plot(self, data, style="Line"):
        self.axes.clear()
        options = {"markersize": 4, "label": "Data", **PLOT_STYLES[style]}

        if data.x_errors is None and data.y_errors is None:
            self.axes.plot(data.x, data.y, **options)
        else:
            self.axes.errorbar(
                data.x,
                data.y,
                xerr=data.x_errors,
                yerr=data.y_errors,
                capsize=3,
                **options,
            )

        self.axes.set_xlabel(data.x_label)
        self.axes.set_ylabel(data.y_label)
        self.axes.set_title(f"{data.y_label} vs {data.x_label}")
        self.axes.grid(True, alpha=0.3)
        self.draw_idle()


    def add_curve(self, x, y, label):
        self.axes.plot(x, y, linestyle="-", linewidth=2, label=label)
        self.axes.legend()
        self.draw_idle()
