from dataclasses import replace

import numpy as np

from ..core import (
    LIBRARIES,
    PLOT_STYLES,
    Dataset,
    FitSettings,
    FormulaError,
    PlotCodeError,
    PlotSettings,
    ScriptResult,
    ScriptVariables,
    Series,
    Uncertainty,
    align_columns,
    as_series,
    column_index,
    column_letter,
    column_references,
    default_plot_title,
    find_model,
    normalize_formula,
    propagation_formula,
    round_significant,
    run_script,
    same_columns,
    sort_names,
    split_key,
    split_script,
)

PREVIEW_LENGTH = 20


class SheetColumns:
    def __init__(self, table):
        self.table = table


    def __getitem__(self, name):
        letters = [column_letter(i) for i in range(self.table.columnCount())]
        names = self.table.column_names()
        if name not in letters:
            if name not in names:
                raise KeyError(f"This sheet has no column '{name}'")
            name = letters[names.index(name)]
        return align_columns({name: self.table.numeric_columns([name])[name]})[name]


class ScriptSession:
    def __init__(self, window):
        self.window = window
        self.table = window.table
        self.variables = ScriptVariables(
            **LIBRARIES,
            plot=self.plot,
            fit=self.fit,
            formula=self.formula,
            rename=self.rename,
            propagate=self.propagate,
            sheet=self.sheet,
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


    def propagate(self, column, into, **errors):
        name = column_letter(self.find_column(column))
        target = self.find_column(into)
        sources = {
            key: Dataset.error_source(self.find_error(error))
            for key, error in errors.items()
        }
        self.save_columns()
        formula = propagation_formula(name, self.table.formulas, sources)
        self.start_changes()
        self.table.write_uncertainty(name, target, formula)
        letter = column_letter(target)
        self.changed_names.add(letter)
        self.load_columns([letter])


    def sheet(self, name):
        names = self.window.sheets.names()
        if name not in names:
            raise ValueError(f"There is no sheet '{name}', use: {', '.join(names)}")
        self.save_columns()
        return SheetColumns(self.window.sheets.tables()[names.index(name)])


    def plot(self, x, y, style="Scatter", x_error=None, y_error=None, title=None):
        self.draw(PlotSettings(self.read_series(x, y, style, x_error, y_error)), title)


    def fit(
        self,
        x,
        y,
        model="Linear",
        style="Scatter",
        x_error=None,
        y_error=None,
        title=None,
        series=None,
        x_range=None,
        residuals=False,
    ):
        data = self.read_series(x, y, style, x_error, y_error)
        fits = self.read_fits(model, x_range, series, len(data))
        settings = PlotSettings(
            tuple(
                replace(item, fit=item_fit)
                for item, item_fit in zip(data, fits, strict=True)
            ),
            residuals=bool(residuals),
        )
        results = self.draw(settings, title)
        if len(results) == 1:
            return next(iter(results.values()))
        return [results.get(index) for index in range(len(data))]


    def read_fits(self, model, x_range, series, count):
        if series is not None and series not in range(count):
            raise ValueError(f"There is no series {series}, the first one is 0")
        models = list(model) if isinstance(model, (list, tuple)) else [model] * count
        ranges = list(x_range) if self.is_range_list(x_range) else [x_range] * count
        if len(models) != count or len(ranges) != count:
            raise ValueError("Give one model and x_range for all series or for each one")

        fits = [
            None
            if name is None or series not in (None, index)
            else FitSettings(find_model(name).name, self.read_x_range(limits))
            for index, (name, limits) in enumerate(zip(models, ranges, strict=True))
        ]
        if not any(fits):
            raise ValueError("Give a model for at least one series")
        return fits


    @staticmethod
    def is_range_list(x_range):
        return isinstance(x_range, (list, tuple)) and any(
            isinstance(item, (list, tuple)) for item in x_range
        )


    @staticmethod
    def read_x_range(x_range):
        if x_range is None:
            return None
        if not isinstance(x_range, (list, tuple)) or len(x_range) != 2:
            raise ValueError("x_range needs two values, for example x_range=(0, 5)")
        low, high = (None if value is None else float(value) for value in x_range)
        return None if low is None and high is None else (low, high)


    def read_series(self, *options):
        self.save_columns()
        options = [
            list(value) if isinstance(value, (list, tuple)) else [value]
            for value in options
        ]
        count = max(len(values) for values in options)
        if any(len(values) not in (1, count) for values in options):
            raise ValueError("Give one value for all series or one for each of them")
        options = [values * (count // len(values)) for values in options]

        series = []
        for x, y, style, x_error, y_error in zip(*options, strict=True):
            self.check_choice("style", style, PLOT_STYLES)
            series.append(
                Series(
                    x_column=self.find_column(x),
                    y_column=self.find_column(y),
                    x_error=self.find_error(x_error),
                    y_error=self.find_error(y_error),
                    style=style,
                )
            )
        return tuple(series)


    def draw(self, settings, title):
        title = title or default_plot_title(*self.window.letters(settings))
        self.plots.append(title)

        panel = self.window.plot_tabs.find_panel(title)
        if panel is not None and panel.shows(settings):
            self.window.plot_tabs.setCurrentWidget(panel)
            return panel.results
        return self.window.draw_plot(settings, title)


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
