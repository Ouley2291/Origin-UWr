import numpy as np

from ..core import (
    LIBRARIES,
    MODELS,
    PlotCodeError,
    ScriptVariables,
    Uncertainty,
    align_columns,
    as_series,
    column_index,
    column_letter,
    column_references,
    normalize_formula,
    round_significant,
    run_script,
    split_key,
)
from .control_panel import PlotSettings
from .plot_canvas import PLOT_STYLES


class ScriptSession:
    def __init__(self, window):
        self.window = window
        self.table = window.table
        self.variables = ScriptVariables(
            **LIBRARIES, plot=self.plot, fit=self.fit, formula=self.formula
        )
        self.saved = {}
        self.has_changes = False


    def run(self, code):
        try:
            self.load_columns(self.used_columns(code))
            result = run_script(code, self.variables)
            if result.error is None:
                self.save_columns()
        finally:
            if self.has_changes:
                self.table.undo_stack.endMacro()
        return result


    def used_columns(self, code):
        try:
            return column_references(code, self.existing_columns())
        except PlotCodeError:
            return []


    def existing_columns(self):
        return {column_letter(index) for index in range(self.table.columnCount())}


    def load_columns(self, names):
        names = self.existing_columns() & set(names)
        loaded = self.table.numeric_columns(names)
        for name in names:
            values = align_columns({name: loaded[name]})[name]
            self.variables[name] = values
            self.saved[name] = values


    def save_columns(self):
        columns = {}
        for name in self.existing_columns() & self.variables.keys():
            values = as_series(self.variables[name])
            if values is not None and not self.is_saved(name, values):
                columns[name] = values
        if not columns:
            return

        self.start_changes()
        rounded = {
            name: self.round_changes(name, values) for name, values in columns.items()
        }
        self.table.write_columns(rounded, text="Run Python")
        self.saved.update({name: values.copy() for name, values in columns.items()})


    def round_changes(self, name, values):
        rounded = round_significant(values)
        before = self.saved.get(name, np.array([]))
        count = min(len(before), len(values))
        same = before[:count] == values[:count]
        rounded[:count][same] = values[:count][same]
        return rounded


    def is_saved(self, name, values):
        return name in self.saved and np.array_equal(
            self.saved[name], values, equal_nan=True
        )


    def start_changes(self):
        if not self.has_changes:
            self.table.undo_stack.beginMacro("Run Python")
            self.has_changes = True


    def formula(self, target, text):
        name, row = split_key(str(target))
        if name not in self.existing_columns():
            raise ValueError(f"'{target}' is not a column or a cell like C[0]")
        self.save_columns()
        self.start_changes()
        if row is None:
            self.table.set_formula(name, text)
        else:
            self.table.enter_formula(target, normalize_formula(text))
        self.load_columns([name])


    def plot(self, x, y, style="Scatter", x_error=None, y_error=None, title=None):
        self.draw(x, y, style, x_error, y_error, title)


    def fit(
        self,
        x,
        y,
        model="Linear",
        style="Scatter",
        x_error=None,
        y_error=None,
        title=None,
    ):
        self.check_choice("model", model, MODELS)
        return self.draw(x, y, style, x_error, y_error, title, model)


    def draw(self, x, y, style, x_error, y_error, title, model=None):
        self.check_choice("style", style, PLOT_STYLES)
        self.save_columns()
        settings = PlotSettings(
            x_column=self.find_column(x),
            y_column=self.find_column(y),
            x_error=self.find_error(x_error),
            y_error=self.find_error(y_error),
            style=style,
        )
        names = [column_letter(i) for i in (settings.y_column, settings.x_column)]
        return self.window.draw_plot(settings, model, title or " vs ".join(names))


    @staticmethod
    def check_choice(label, value, choices):
        if value not in choices:
            raise ValueError(f"Unknown {label} '{value}', use: {', '.join(choices)}")


    def find_column(self, value):
        if isinstance(value, str) and value in self.existing_columns():
            return column_index(value)
        for name, variable in self.variables.items():
            if variable is value and name in self.existing_columns():
                return column_index(name)
        raise ValueError(
            "Plots need table columns. Save the result first, "
            "for example: C = A * 2, then plot(A, C)"
        )


    def find_error(self, value):
        if value is None:
            return None
        if np.ndim(value) == 0 and not isinstance(value, str):
            return Uncertainty.constant(float(value))
        return Uncertainty.from_column(self.find_column(value))
