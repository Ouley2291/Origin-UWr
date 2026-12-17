from dataclasses import asdict

import matplotlib
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Signal

from ..core import (
    PlotCodeError,
    align_columns,
    columns_code,
    generate_plot_code,
    missing_columns,
    run_plot_code,
    same_columns,
    split_plot_code,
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
    columns_changed = Signal()
    columns_edited = Signal(object)

    def __init__(self, parent=None, column_source=None):
        self.figure = Figure(layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)

        self.plot_theme = APP_THEME
        self.column_source = column_source
        self.is_linked = column_source is not None
        self.has_plot = False
        self.columns = {}
        self.generated_body = generate_plot_code()
        self.body = self.generated_body
        self.render()


    @property
    def has_custom_code(self):
        return self.body != self.generated_body


    @property
    def code(self):
        return columns_code(self.columns) + self.body


    @property
    def generated_code(self):
        return columns_code(self.columns) + self.generated_body


    def set_plot_theme(self, theme):
        self.plot_theme = theme
        self.render()


    def plot(self, data, style="Line", result=None):
        self.has_plot = True
        self.is_linked = self.column_source is not None
        self.columns = data.columns
        self.generated_body = generate_plot_code(data, PLOT_STYLES[style], result)
        self.body = self.generated_body
        self.render()
        self.plot_replaced.emit()


    def unlink(self):
        self.is_linked = False


    def refresh_columns(self):
        if not self.is_linked or not self.columns:
            return
        columns = self.column_source(self.columns)
        if same_columns(columns, self.columns):
            return
        self.columns = columns
        self.render()
        self.columns_changed.emit()


    def apply_code(self, code):
        edited, body, runnable = split_plot_code(code, self.columns)
        columns = self.merge_columns(edited, body)
        try:
            self.draw_plot(runnable, self.plot_theme, columns)
            self.check_drawing()
        except PlotCodeError:
            self.render()
            raise

        before = self.columns
        self.columns = columns
        self.body = body
        self.draw_idle()
        self.announce_changes(before)


    def merge_columns(self, edited, body):
        columns = {**self.columns, **edited}
        if self.is_linked:
            missing = [name for name in missing_columns(body) if name not in columns]
            columns.update(self.column_source(missing))
        return align_columns(columns)


    def announce_changes(self, before):
        if same_columns(before, self.columns):
            return
        changed = {
            name: values
            for name, values in self.columns.items()
            if name in before
            and not same_columns({name: before[name]}, {name: values})
        }
        if self.is_linked and changed:
            self.columns_edited.emit(changed)
        self.columns_changed.emit()


    def check_drawing(self):
        try:
            self.figure.draw_without_rendering()
        except Exception as error:
            raise PlotCodeError(f"{type(error).__name__}: {error}") from error


    def render(self):
        try:
            self.draw_plot(self.runnable_code(), self.plot_theme, self.columns)
        except PlotCodeError as error:
            self.show_error(error)
        self.draw_idle()


    def runnable_code(self):
        return "\n" * columns_code(self.columns).count("\n") + self.body


    def draw_plot(self, code, theme, columns):
        with matplotlib.rc_context(theme.rc()):
            self.figure.clear()
            self.figure.set_facecolor(theme.background)
            self.axes = self.figure.add_subplot()
            run_plot_code(code, self.figure, self.axes, theme, columns)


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
        return standalone_script(code, theme.rc(), asdict(theme))


    def export(self, path, theme):
        try:
            self.draw_plot(self.runnable_code(), theme, self.columns)
            with matplotlib.rc_context(theme.rc()):
                self.figure.savefig(path, dpi=EXPORT_DPI, facecolor=theme.background)
        finally:
            self.render()
