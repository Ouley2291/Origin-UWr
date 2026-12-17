from dataclasses import asdict

import matplotlib
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal

from ..core import (
    PlotCodeError,
    generate_plot_code,
    run_plot_code,
    standalone_script,
)
from .plot_themes import APP_THEME

PLOT_STYLES = {
    "Line": {"linestyle": "-", "marker": ""},
    "Scatter": {"linestyle": "", "marker": "o"},
    "Line + markers": {"linestyle": "-", "marker": "o"},
}
EXPORT_DPI = 300


class PlotCanvas(FigureCanvasQTAgg):
    plot_replaced = Signal()

    def __init__(self, parent=None):
        self.figure = Figure(layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)

        self.plot_theme = APP_THEME
        self.data = None
        self.generated_code = generate_plot_code()
        self.code = self.generated_code
        self.render()


    @property
    def has_custom_code(self):
        return self.code != self.generated_code


    def set_plot_theme(self, theme):
        self.plot_theme = theme
        self.render()


    def plot(self, data, style="Line", result=None):
        self.data = data
        self.generated_code = generate_plot_code(data, PLOT_STYLES[style], result)
        self.code = self.generated_code
        self.render()
        self.plot_replaced.emit()


    def apply_code(self, code):
        try:
            self.draw_plot(code, self.plot_theme)
            self.check_drawing()
        except PlotCodeError:
            self.render()
            raise
        self.code = code
        self.draw_idle()


    def check_drawing(self):
        try:
            self.figure.draw_without_rendering()
        except Exception as error:
            raise PlotCodeError(f"{type(error).__name__}: {error}") from error


    def render(self):
        try:
            self.draw_plot(self.code, self.plot_theme)
        except PlotCodeError as error:
            self.show_error(error)
        self.draw_idle()


    def draw_plot(self, code, theme):
        with matplotlib.rc_context(theme.rc()):
            self.figure.clear()
            self.figure.set_facecolor(theme.background)
            self.axes = self.figure.add_subplot()
            run_plot_code(code, self.figure, self.axes, theme, self.data)


    def show_error(self, error):
        self.figure.clear()
        self.figure.text(
            0.5,
            0.5,
            f"Plot code failed\n{error}",
            color=self.plot_theme.text_color,
            ha="center",
            va="center",
            wrap=True,
            parse_math=False,
        )


    def script(self, code):
        theme = self.plot_theme
        return standalone_script(code, theme.rc(), asdict(theme), self.data)


    def export(self, path, theme):
        try:
            self.draw_plot(self.code, theme)
            with matplotlib.rc_context(theme.rc()):
                self.figure.savefig(path, dpi=EXPORT_DPI, facecolor=theme.background)
        finally:
            self.render()
