import numpy as np

from ..core import (
    LIBRARIES,
    MODELS,
    FormulaError,
    PlotCodeError,
    ScriptResult,
    ScriptVariables,
    Uncertainty,
    align_columns,
    as_series,
    column_index,
    column_letter,
    column_references,
    default_plot_title,
    normalize_formula,
    round_significant,
    run_script,
    same_columns,
    sort_names,
    split_key,
    split_script,
)
from .control_panel import PlotSettings
from .plot_canvas import PLOT_STYLES

PREVIEW_LENGTH = 20


class ScriptSession:
    def __init__(self, window):
        self.window = window
        self.table = window.table
        self.variables = ScriptVariables(
            **LIBRARIES, plot=self.plot, fit=self.fit, formula=self.formula, rename=self.rename
        )
        self.saved = {}
        self.has_changes = False
        self.body = ""
        self.changed_names = set()
        self.plots = []
        self.renamed = []


    @property
    def messages(self):
        lines = []
        for name in sort_names(self.changed_names):
            if name in self.table.formulas:
                lines.append(f"[formula] {name} = {self.table.formulas[name]}")
            elif split_key(name)[1] is None:
                values = align_columns(self.table.numeric_columns([name]))[name]
                shown = np.array2string(values, threshold=PREVIEW_LENGTH)
                lines.append(f"[table] {name} = {shown}")
        lines += [f"[name] {text}" for text in self.renamed]
        return lines + [f"[plot] {title}" for title in self.plots]


    def run(self, code, names=()):
        result = None
        try:
            parts = split_script(
                code, names, self.table.formulas, self.table.numeric_columns
            )
            self.body = parts.body
            self.save_project_data(parts)
            self.load_columns(
                column_references(parts.runnable, self.existing_columns())
            )
            result = run_script(parts.runnable, self.variables)
            if result.error is None:
                self.save_columns()
        except PlotCodeError as error:
            result = ScriptResult("", error)
        except FormulaError as error:
            result = ScriptResult("", PlotCodeError(str(error)))
        finally:
            self.finish_changes(result is not None and result.error is None)
        return result


    def finish_changes(self, succeeded):
        if not self.has_changes:
            return
        stack = self.table.undo_stack
        stack.endMacro()
        if not succeeded:
            stack.undo()
            stack.command(stack.index()).setObsolete(True)
            stack.redo()


    def save_project_data(self, parts):
        columns = {
            name: values
            for name, values in parts.columns.items()
            if not self.is_in_table(name, values)
        }
        formulas = {
            key: formula
            for key, formula in parts.formulas.items()
            if self.table.formulas.get(key) != formula or split_key(key)[0] in columns
        }
        if columns or formulas:
            self.start_changes()
            self.table.write_columns(columns, formulas, "Run Python")
            self.changed_names |= columns.keys() | formulas.keys()


    def is_in_table(self, name, values):
        current = self.table.numeric_columns([name])
        return name not in self.table.formulas and same_columns(
            align_columns({name: current[name]}), align_columns({name: values})
        )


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
        self.changed_names |= columns.keys()
        self.saved.update({name: values.copy() for name, values in columns.items()})


    def round_changes(self, name, values):
        rounded = round_significant(values)
        before = self.saved.get(name, np.array([]))
        count = min(len(before), len(values))
        same = before[:count] == values[:count]
        rounded[:count][same] = values[:count][same]
        return rounded


    def is_saved(self, name, values):
        return name in self.saved and any(
            np.array_equal(self.saved[name], version, equal_nan=True)
            for version in (values, round_significant(values))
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
        self.changed_names.add(str(target))
        self.load_columns([name])


    def rename(self, column, name):
        index = self.find_column(column)
        self.start_changes()
        self.table.rename_column(index, str(name))
        self.renamed.append(f"{column_letter(index)}: {self.table.column_name(index)}")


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
        names = [column_letter(i) for i in (settings.x_column, settings.y_column)]
        title = title or default_plot_title(*names)
        self.plots.append(title)

        panel = self.window.plot_tabs.find_panel(title)
        if panel is not None and panel.shows(settings, model):
            self.window.plot_tabs.setCurrentWidget(panel)
            return panel.fit_result
        return self.window.draw_plot(settings, model, title)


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
