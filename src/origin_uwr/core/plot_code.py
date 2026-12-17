import ast
import math
import re
import textwrap
from dataclasses import dataclass

import numpy as np

from .formulas import (
    FormulaError,
    as_series,
    calculation_order,
    evaluate_formula,
    expression_names,
    is_column_name,
)
from .libraries import LIBRARIES, import_lines

CODE_NAME = "<plot code>"
LINE_WIDTH = 88
SERIES_COLOR_COUNT = 5

GRID_CODE = """\
if theme.show_grid:
    ax.grid(True, color=theme.grid_color, linewidth=0.8)
"""

RESIDUALS_AXES_CODE = """\
grid = fig.add_gridspec(2, 1, height_ratios=[3, 1])
ax.set_subplotspec(grid[0])
ax_residuals = fig.add_subplot(grid[1], sharex=ax)
ax_residuals.set_xlabel(ax.get_xlabel())
ax_residuals.set_ylabel('Residuals')
ax.set_xlabel('')
ax.tick_params(labelbottom=False)
ax_residuals.axhline(0, color=theme.fit_color, linewidth=theme.data_line_width)
if theme.show_grid:
    ax_residuals.grid(True, color=theme.grid_color, linewidth=0.8)
"""

SCRIPT_IMPORTS = """\
from types import SimpleNamespace

import matplotlib.pyplot as plt
import numpy as np
"""


class PlotCodeError(ValueError):
    def __init__(self, message, line=None):
        super().__init__(f"Line {line}: {message}" if line else message)
        self.line = line


@dataclass
class PlotCodeParts:
    columns: dict[str, np.ndarray]
    formulas: dict[str, str]
    body: str
    runnable: str
    local_names: list[str]


def generate_plot_code(data=None, style=None, fits=None, others=(), residuals=False):
    if data is None:
        return GRID_CODE

    series = [(data, style or {}), *others]
    pairs = [(item.x_label, item.y_label) for item, _ in series]
    labels = series_labels(pairs) if others else ["Data"]

    parts = [GRID_CODE]
    for index, (item, options) in enumerate(series):
        parts.append(selection_code(item, name_suffix(index)))
        parts.append(data_code(item, options, labels[index], index))
    parts.append("".join(f"{line}\n" for line in label_lines(pairs)))

    fits = fits or {}
    if fits and residuals:
        parts.append(RESIDUALS_AXES_CODE)
    for index, result in fits.items():
        item, options = series[index]
        label = fit_label(labels[index], result.model.name, len(series))
        parts.append(fit_code(result, label, index, options))
        if residuals:
            parts.append(residuals_code(result, item, index))
    if fits or others:
        parts.append("ax.legend()\n")
    return "\n".join(parts)


def name_suffix(index):
    return f"_{index + 1}" if index else ""


def selection_code(data, suffix=""):
    used = [data.x, data.y]
    used += [name for name in (data.x_error, data.y_error) if isinstance(name, str)]
    checks = " & ".join(f"~np.isnan({name})" for name in dict.fromkeys(used))
    valid = f"valid{suffix}"
    code = (
        f"{valid} = {checks}\n"
        f"x{suffix} = {data.x}[{valid}]\n"
        f"y{suffix} = {data.y}[{valid}]\n"
    )
    for name, error in (("x_errors", data.x_error), ("y_errors", data.y_error)):
        if isinstance(error, str):
            code += f"{name}{suffix} = {error}[{valid}]\n"
        elif error is not None:
            code += f"{name}{suffix} = {number_code(error)}\n"
    return code


def data_code(data, style, label="Data", index=0):
    suffix = name_suffix(index)
    errors = []
    if data.x_error is not None:
        errors.append(f"xerr=x_errors{suffix}")
    if data.y_error is not None:
        errors.append(f"yerr=y_errors{suffix}")
    if errors:
        errors += ["elinewidth=theme.data_line_width", "capsize=3"]

    return call_code(
        "ax.errorbar" if errors else "ax.plot",
        [
            f"x{suffix}",
            f"y{suffix}",
            *errors,
            f"color={series_color(index)}",
            "linewidth=theme.data_line_width",
            "markersize=theme.marker_size",
            *(f"{name}={value!r}" for name, value in style.items()),
            f"label={label!r}",
        ],
    )


def series_color(index):
    if index == 0:
        return "theme.data_color"
    return f"theme.series_colors[{(index - 1) % SERIES_COLOR_COUNT}]"


def series_labels(pairs):
    names = [y_label for _, y_label in pairs]
    return [
        f"{y_label} vs {x_label}" if names.count(y_label) > 1 else y_label
        for x_label, y_label in pairs
    ]


def label_lines(pairs):
    x_label = ", ".join(dict.fromkeys(x_label for x_label, _ in pairs))
    y_label = ", ".join(dict.fromkeys(y_label for _, y_label in pairs))
    title = f"{y_label} vs {x_label}"
    return [
        f"ax.set_xlabel({x_label!r})",
        f"ax.set_ylabel({y_label!r})",
        f"ax.set_title({title!r})",
    ]


def fit_label(label, model_name, series_count):
    return model_name if series_count == 1 else f"{label}: {model_name}"


def renamed_lines(old_pairs, new_pairs, models):
    old_lines = label_lines(old_pairs) + legend_lines(old_pairs, models)
    new_lines = label_lines(new_pairs) + legend_lines(new_pairs, models)
    return dict(zip(old_lines, new_lines, strict=True))


def legend_lines(pairs, models):
    if len(pairs) == 1:
        return []
    labels = series_labels(pairs)
    names = labels + [
        fit_label(label, model, len(pairs))
        for label, model in zip(labels, models, strict=True)
        if model is not None
    ]
    return [f"    label={name!r}," for name in names]


def replace_lines(code, renamed):
    return "\n".join(renamed.get(line, line) for line in code.split("\n"))


def fit_color(index):
    return series_color(index) if index else "theme.fit_color"


def fit_line(index, style):
    return "--" if index and style.get("linestyle") else "-"


def fit_code(result, label, index=0, style=None):
    parameters = "".join(
        f"{name} = {number_code(value)}\n"
        for name, value in zip(result.model.code_names, result.parameters, strict=True)
    )
    x = f"x{name_suffix(index)}"
    mask = ""
    if result.x_range is not None:
        mask = f"fitted = {range_code(x, result.x_range)}\n"
        x = f"{x}[fitted]"
    curve = call_code(
        "ax.plot",
        [
            "x_fit",
            "y_fit",
            f"color={fit_color(index)}",
            "linewidth=theme.fit_line_width",
            f"linestyle={fit_line(index, style or {})!r}",
            f"label={label!r}",
        ],
    )
    return (
        f"{parameters}"
        f"{mask}"
        f"x_fit = np.linspace({x}.min(), {x}.max(), 500)\n"
        f"y_fit = {result.model.expression}\n"
        f"{curve}"
    )


def range_code(x, x_range):
    low, high = x_range
    checks = []
    if low is not None:
        checks.append(f"({x} >= {number_code(low)})")
    if high is not None:
        checks.append(f"({x} <= {number_code(high)})")
    return " & ".join(checks)


def residuals_code(result, data, index=0):
    suffix = name_suffix(index)
    selected = "" if result.x_range is None else "[fitted]"
    model = re.sub(r"\bx_fit\b", f"x{suffix}", result.model.expression)
    errors = []
    if data.y_error is not None:
        is_column = isinstance(data.y_error, str)
        errors = [
            f"yerr=y_errors{suffix}{selected if is_column else ''}",
            "elinewidth=theme.data_line_width",
            "capsize=3",
        ]
    points = call_code(
        "ax_residuals.errorbar" if errors else "ax_residuals.plot",
        [
            f"x{suffix}{selected}",
            f"residuals{selected}",
            *errors,
            f"color={series_color(index)}",
            "linestyle=''",
            "marker='o'",
            "markersize=theme.marker_size",
        ],
    )
    return f"residuals = y{suffix} - ({model})\n{points}"


def call_code(function, arguments):
    lines = "".join(f"    {argument},\n" for argument in arguments)
    return f"{function}(\n{lines})\n"


def number_code(value):
    value = float(value)
    if math.isnan(value):
        return "np.nan"
    if math.isinf(value):
        return "np.inf" if value > 0 else "-np.inf"
    return repr(value)


def columns_code(columns, formulas=None):
    if not columns:
        return ""
    formulas = formulas or {}
    arrays = [
        array_code(name, values)
        for name, values in columns.items()
        if name not in formulas
    ]
    calculated = [
        f"{name} = {formulas[name]}\n" for name in calculation_order(formulas)
    ]
    return "".join(arrays + calculated) + "\n"


def array_code(name, values):
    numbers = ", ".join(number_code(value) for value in values)
    line = f"{name} = np.array([{numbers}])\n"
    if len(line) <= LINE_WIDTH:
        return line

    wrapped = textwrap.fill(
        numbers,
        width=LINE_WIDTH,
        initial_indent="    ",
        subsequent_indent="    ",
        break_on_hyphens=False,
    )
    return f"{name} = np.array([\n{wrapped}\n])\n"


def split_plot_code(code, names, look_up):
    tree = parse(code)
    first = first_assignments(tree)
    nodes = {}

    columns = {}
    for name, node in first.items():
        values = constant_column(name, node, names, look_up)
        if values is not None:
            columns[name] = values
            nodes[name] = node

    formulas, local_names = find_formulas(tree, first, columns, look_up)
    nodes.update({name: first[name] for name in formulas})

    used_lines = statement_lines(tree, nodes.values())
    return PlotCodeParts(
        columns=columns,
        formulas=formulas,
        body=remove_lines(code, used_lines),
        runnable=blank_lines(code, used_lines),
        local_names=local_names,
    )


def remove_column_lines(code, names):
    tree = parse(code)
    nodes = [
        node
        for name, node in first_assignments(tree).items()
        if name in names and all(map(is_column_name, expression_names(node.value)))
    ]
    return remove_lines(code, statement_lines(tree, nodes))


def remove_lines(code, numbers):
    lines = enumerate(code.split("\n"), 1)
    kept = "\n".join(line for number, line in lines if number not in numbers)
    return kept.lstrip("\n")


def blank_lines(code, numbers):
    lines = enumerate(code.split("\n"), 1)
    return "\n".join("" if number in numbers else line for number, line in lines)


def parse(code):
    try:
        return ast.parse(code, CODE_NAME)
    except SyntaxError as error:
        raise PlotCodeError(f"SyntaxError: {error.msg}", error.lineno) from error
    except (ValueError, RecursionError, MemoryError) as error:
        raise PlotCodeError(describe(error)) from error


def first_assignments(tree):
    found = {}
    assigned = set()
    for node in tree.body:
        name = assigned_name(node)
        if name and is_column_name(name) and name not in assigned:
            found[name] = node
        assigned |= stored_names(node)
    return found


def assigned_name(node):
    if (
        isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
    ):
        return node.targets[0].id
    return None


def constant_column(name, node, names, look_up):
    if expression_names(node.value):
        return None
    if name in names:
        return evaluate(node)
    if name not in look_up([name]):
        return None
    try:
        return evaluate(node)
    except PlotCodeError:
        return None


def find_formulas(tree, first, columns, look_up):
    formulas = {}
    local_names = []
    changed_by_code = set()

    for node in tree.body:
        name = assigned_name(node)
        is_first = first.get(name) is node
        if is_first and name in columns:
            continue
        if is_first and is_formula(name, node, changed_by_code, columns, look_up):
            formulas[name] = ast.unparse(node.value)
            continue
        if is_first:
            local_names.append(name)
        changed_by_code |= stored_names(node)
    return formulas, local_names


def is_formula(name, node, changed_by_code, columns, look_up):
    inputs = expression_names(node.value)
    if not inputs or name in inputs or inputs & changed_by_code:
        return False
    if not all(map(is_column_name, inputs)):
        return False

    available = {**look_up([name, *inputs]), **columns}
    if not {name, *inputs} <= available.keys():
        return False
    try:
        result = evaluate_formula(ast.unparse(node.value), available)
    except FormulaError as error:
        raise PlotCodeError(str(error), node.lineno) from error
    return as_series(result) is not None


def statement_lines(tree, nodes):
    nodes = list(nodes)
    used = {
        number for node in nodes for number in range(node.lineno, node.end_lineno + 1)
    }
    for node in tree.body:
        if node not in nodes and (node.lineno in used or node.end_lineno in used):
            raise PlotCodeError("Keep each column on a separate line", node.lineno)
    return used


def evaluate(node):
    expression = compile(ast.Expression(node.value), CODE_NAME, "eval")
    try:
        values = np.array(eval(expression, dict(LIBRARIES)), dtype=float)
    except Exception as error:
        raise PlotCodeError(describe(error), node.lineno) from error
    if values.ndim != 1:
        raise PlotCodeError("A column must be a one-dimensional array", node.lineno)
    return values


def column_references(code, known):
    tree = parse(code)
    loaded = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Load)
        and is_column_name(node.id)
    }
    stored = stored_names(tree)
    return {name for name in loaded if name in known or name not in stored}


def stored_names(tree):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)
        elif isinstance(node, ast.arg):
            names.add(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, ast.alias):
            names.add(node.asname or node.name)
    return names


def run_plot_code(code, figure, axes, theme, columns=None):
    variables = {**LIBRARIES, "fig": figure, "ax": axes, "theme": theme}
    for name, values in (columns or {}).items():
        variables[name] = values.copy()

    try:
        exec(compile(code, CODE_NAME, "exec"), variables)
    except SyntaxError as error:
        raise PlotCodeError(f"SyntaxError: {error.msg}", error.lineno) from error
    except (Exception, SystemExit) as error:
        raise PlotCodeError(describe(error), error_line(error)) from error
    return variables


def describe(error):
    return f"{type(error).__name__}: {error}"


def error_line(error):
    line = None
    traceback = error.__traceback__
    while traceback is not None:
        if traceback.tb_frame.f_code.co_filename == CODE_NAME:
            line = traceback.tb_lineno
        traceback = traceback.tb_next
    return line


def standalone_script(code, rc, theme_values):
    parts = [
        import_lines(code) + SCRIPT_IMPORTS,
        f"plt.rcParams.update({dict_code(rc)})\n",
        f"theme = SimpleNamespace(**{dict_code(theme_values)})\n",
        "fig, ax = plt.subplots(layout='constrained')\n",
        code.rstrip() + "\n",
        "plt.show()\n",
    ]
    return "\n".join(parts)


def dict_code(values):
    lines = "".join(f"    {name!r}: {value!r},\n" for name, value in values.items())
    return f"{{\n{lines}}}"
