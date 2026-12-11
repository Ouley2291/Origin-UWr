import matplotlib
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from .plot_themes import APP_THEME

PLOT_STYLES = {
    "Line": {"linestyle": "-", "marker": ""},
    "Scatter": {"linestyle": "", "marker": "o"},
    "Line + markers": {"linestyle": "-", "marker": "o"},
}
EXPORT_DPI = 300


class PlotCanvas(FigureCanvasQTAgg):
    def __init__(self, parent=None):
        self.figure = Figure(layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)

        self.plot_theme = APP_THEME
        self.data = None
        self.style = "Line"
        self.curve = None
        self.render()


    def set_plot_theme(self, theme):
        self.plot_theme = theme
        self.render()


    def clear_plot(self):
        self.data = None
        self.curve = None
        self.render()


    def plot(self, data, style="Line"):
        self.data = data
        self.style = style
        self.curve = None
        self.render()


    def add_curve(self, x, y, label):
        self.curve = (x, y, label)
        self.render()


    def render(self, theme=None):
        theme = theme or self.plot_theme

        with matplotlib.rc_context(theme.rc()):
            self.figure.clear()
            self.figure.set_facecolor(theme.background)
            self.axes = self.figure.add_subplot()
            if theme.show_grid:
                self.axes.grid(True, color=theme.grid_color, linewidth=0.8)

            if self.data is not None:
                self.draw_data(theme)
            if self.curve is not None:
                self.draw_curve(theme)

        self.draw_idle()


    def draw_data(self, theme):
        data = self.data
        options = {
            "color": theme.data_color,
            "linewidth": theme.data_line_width,
            "markersize": theme.marker_size,
            "label": "Data",
            **PLOT_STYLES[self.style],
        }

        if data.x_errors is None and data.y_errors is None:
            self.axes.plot(data.x, data.y, **options)
        else:
            self.axes.errorbar(
                data.x,
                data.y,
                xerr=data.x_errors,
                yerr=data.y_errors,
                elinewidth=theme.data_line_width,
                capsize=3,
                **options,
            )

        self.axes.set_xlabel(data.x_label)
        self.axes.set_ylabel(data.y_label)
        self.axes.set_title(f"{data.y_label} vs {data.x_label}")


    def draw_curve(self, theme):
        x, y, label = self.curve
        self.axes.plot(
            x,
            y,
            color=theme.fit_color,
            linestyle="-",
            linewidth=theme.fit_line_width,
            label=label,
        )
        self.axes.legend()


    def export(self, path, theme):
        self.render(theme)
        try:
            with matplotlib.rc_context(theme.rc()):
                self.figure.savefig(path, dpi=EXPORT_DPI, facecolor=theme.background)
        finally:
            self.render()
