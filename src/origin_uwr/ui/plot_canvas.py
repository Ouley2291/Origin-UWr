from dataclasses import asdict

import matplotlib
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.widgets import SpanSelector
from PySide6.QtCore import Signal

from ..core import (
    PLOT_STYLES,
    FormulaError,
    PlotCodeError,
    align_columns,
    as_series,
    calculate_all,
    column_references,
    columns_code,
    formula_inputs,
    generate_plot_code,
    replace_lines,
    run_plot_code,
    same_columns,
    sort_names,
    split_plot_code,
    standalone_script,
    with_inputs,
)
from .plot_themes import APP_THEME

EXPORT_DPI = 300


class PlotCanvas(FigureCanvasQTAgg):
    plot_replaced = Signal()
    columns_changed = Signal()
    code_changed = Signal()
    labels_changed = Signal(object)
    range_picked = Signal(float, float)

    def __init__(self, parent=None, column_source=None):
        self.figure = Figure(layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)

        self.plot_theme = APP_THEME
        self.column_source = column_source
        self.has_plot = False
        self.columns = {}
        self.formulas = {}
        self.plotted_names = set()
        self.range_selector = None
        self.generated_body = generate_plot_code()
        self.body = self.generated_body
        self.render()


    @property
    def is_linked(self):
        return self.column_source is not None


    @property
    def has_custom_code(self):
        return self.body != self.generated_body


    @property
    def columns_text(self):
        return columns_code(self.columns, self.formulas)


    @property
    def code(self):
        return self.columns_text + self.body


    @property
    def generated_code(self):
        return self.columns_text + self.generated_body


    def set_plot_theme(self, theme):
        self.plot_theme = theme
        self.render()


    def plot(
        self,
        data,
        style="Line",
        result=None,
        others=(),
        fitted=0,
        residuals=False,
    ):
        self.has_plot = True
        columns = dict(data.columns)
        for other, _ in others:
            columns.update(other.columns)
        self.columns = align_columns(
            {name: columns[name] for name in sort_names(columns)}
        )
        self.formulas = {}
        self.plotted_names = set(columns)
        if self.is_linked:
            self.columns, self.formulas = self.look_up_with_formulas(columns)
        self.generated_body = generate_plot_code(
            data, PLOT_STYLES[style], result, others, fitted, residuals
        )
        self.body = self.generated_body
        self.render()
        self.plot_replaced.emit()


    def rename_labels(self, renamed):
        self.generated_body = replace_lines(self.generated_body, renamed)
        self.body = replace_lines(self.body, renamed)
        self.render()
        self.labels_changed.emit(renamed)


    def pick_range(self):
        self.range_selector = SpanSelector(
            self.axes,
            self.on_range_selected,
            "horizontal",
            useblit=True,
            props={"facecolor": self.plot_theme.fit_color, "alpha": 0.3},
        )


    def on_range_selected(self, low, high):
        if low == high:
            return
        self.range_selector.set_active(False)
        self.range_selector.set_visible(False)
        self.range_selector = None
        self.draw_idle()
        self.range_picked.emit(low, high)


    def restore(self, state, theme):
        self.plot_theme = theme
        self.has_plot = bool(state.plotted_names)
        self.plotted_names = set(state.plotted_names)
        self.columns, self.formulas = self.look_up_with_formulas(state.names)
        self.generated_body = state.generated_body
        self.body = state.body
        self.render()


    def look_up(self, names):
        if self.is_linked:
            return self.column_source.numeric_columns(names)
        names = with_inputs(names, self.formulas)
        return {name: self.columns[name] for name in names if name in self.columns}


    def look_up_with_formulas(self, names):
        columns = self.look_up(names)
        source = self.column_source if self.is_linked else self
        formulas = {
            name: formula
            for name, formula in source.formulas.items()
            if name in columns
        }
        return columns, formulas


    def refresh_columns(self):
        if self.is_linked and self.columns:
            self.replace_columns(*self.look_up_with_formulas(self.columns))


    def replace_columns(self, columns, formulas):
        if same_columns(columns, self.columns) and formulas == self.formulas:
            return
        self.columns = columns
        self.formulas = formulas
        self.render()
        self.columns_changed.emit()


    def apply_code(self, code):
        parts = split_plot_code(code, self.columns, self.look_up)
        try:
            columns, formulas = self.merge_columns(parts)
            variables = self.draw_plot(parts.runnable, self.plot_theme, columns)
            self.check_drawing()
        except PlotCodeError:
            self.render()
            raise

        edited, new_formulas = self.find_edits(parts, columns)
        self.columns = columns
        self.formulas = formulas
        self.body = parts.body
        self.draw_idle()
        if self.is_linked and (edited or new_formulas):
            self.column_source.write_columns(edited, new_formulas)
        self.columns_changed.emit()
        self.code_changed.emit()

        local = [
            name
            for name in parts.local_names
            if as_series(variables.get(name)) is not None
        ]
        saved = sort_names({*edited, *new_formulas}) if self.is_linked else []
        return saved, local


    def merge_columns(self, parts):
        names = column_references(parts.body, self.columns)
        names |= self.plotted_names | parts.columns.keys() | parts.formulas.keys()
        for formula in parts.formulas.values():
            names |= formula_inputs(formula)

        columns, formulas = self.look_up_with_formulas(names)
        columns.update(parts.columns)
        formulas = {k: v for k, v in formulas.items() if k not in parts.columns}
        formulas.update(parts.formulas)
        try:
            columns = calculate_all(formulas, columns)
        except FormulaError as error:
            raise PlotCodeError(str(error)) from error
        columns = {name: columns[name] for name in sort_names(columns)}
        return align_columns(columns), formulas


    def find_edits(self, parts, columns):
        edited = {
            name: columns[name]
            for name in parts.columns
            if name not in self.columns
            or name in self.formulas
            or not same_columns(
                {name: self.columns[name]}, {name: columns[name]}
            )
        }
        new_formulas = {
            name: formula
            for name, formula in parts.formulas.items()
            if self.formulas.get(name) != formula
        }
        return edited, new_formulas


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
        return "\n" * self.columns_text.count("\n") + self.body


    def draw_plot(self, code, theme, columns):
        with matplotlib.rc_context(theme.rc()):
            self.range_selector = None
            self.figure.clear()
            self.figure.set_facecolor(theme.background)
            self.axes = self.figure.add_subplot()
            return run_plot_code(code, self.figure, self.axes, theme, columns)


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
