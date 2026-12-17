import ast
import math
import re
import textwrap

import numpy as np

CODE_NAME = "<plot code>"
COLUMN_NAME = re.compile(r"[A-Z]{1,2}")
LINE_WIDTH = 88

GRID_CODE = """\
if theme.show_grid:
    ax.grid(True, color=theme.grid_color, linewidth=0.8)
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


def generate_plot_code(data=None, style=None, result=None):
    if data is None:
        return GRID_CODE

    parts = [
        GRID_CODE,
        selection_code(data),
        data_code(data, style or {}),
        labels_code(data),
    ]
    if result is not None:
        parts.append(fit_code(result))
    return "\n".join(parts)


def selection_code(data):
    checks = " & ".join(f"~np.isnan({name})" for name in data.columns)
    code = f"valid = {checks}\nx = {data.x}[valid]\ny = {data.y}[valid]\n"
    for name, error in (("x_errors", data.x_error), ("y_errors", data.y_error)):
        if isinstance(error, str):
            code += f"{name} = {error}[valid]\n"
        elif error is not None:
            code += f"{name} = {number_code(error)}\n"
    return code


def data_code(data, style):
    errors = []
    if data.x_error is not None:
        errors.append("xerr=x_errors")
    if data.y_error is not None:
        errors.append("yerr=y_errors")
    if errors:
        errors += ["elinewidth=theme.data_line_width", "capsize=3"]

    return call_code(
        "ax.errorbar" if errors else "ax.plot",
        [
            "x",
            "y",
            *errors,
            "color=theme.data_color",
            "linewidth=theme.data_line_width",
            "markersize=theme.marker_size",
            *(f"{name}={value!r}" for name, value in style.items()),
            "label='Data'",
        ],
    )


def labels_code(data):
    title = f"{data.y_label} vs {data.x_label}"
    return (
        f"ax.set_xlabel({data.x_label!r})\n"
        f"ax.set_ylabel({data.y_label!r})\n"
        f"ax.set_title({title!r})\n"
    )


def fit_code(result):
    parameters = "".join(
        f"{name} = {number_code(value)}\n"
        for name, value in zip(
            result.model.parameter_names, result.parameters, strict=True
        )
    )
    curve = call_code(
        "ax.plot",
        [
            "x_fit",
            "y_fit",
            "color=theme.fit_color",
            "linewidth=theme.fit_line_width",
            "linestyle='-'",
            f"label={result.model.name!r}",
        ],
    )
    return (
        f"{parameters}"
        "x_fit = np.linspace(x.min(), x.max(), 500)\n"
        f"y_fit = {result.model.expression}\n"
        f"{curve}"
        "ax.legend()\n"
    )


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


def columns_code(columns):
    if not columns:
        return ""
    return "".join(array_code(name, columns[name]) for name in columns) + "\n"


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


def split_plot_code(code, names):
    tree = parse(code)
    statements = column_statements(tree, names)
    used_lines = statement_lines(tree, statements)

    columns = {name: evaluate(node) for name, node in statements.items()}
    lines = code.split("\n")
    body = "\n".join(
        line for number, line in enumerate(lines, 1) if number not in used_lines
    )
    blanked = "\n".join(
        "" if number in used_lines else line for number, line in enumerate(lines, 1)
    )
    return columns, body.lstrip("\n"), blanked


def parse(code):
    try:
        return ast.parse(code, CODE_NAME)
    except SyntaxError as error:
        raise PlotCodeError(f"SyntaxError: {error.msg}", error.lineno) from error
    except (ValueError, RecursionError, MemoryError) as error:
        raise PlotCodeError(describe(error)) from error


def column_statements(tree, names):
    found = {}
    assigned = set()
    for node in tree.body:
        name = assigned_name(node)
        if name in names and name not in assigned and is_constant(node.value):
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


def is_constant(expression):
    return all(
        node.id == "np" for node in ast.walk(expression) if isinstance(node, ast.Name)
    )


def statement_lines(tree, statements):
    nodes = list(statements.values())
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
        values = np.array(eval(expression, {"np": np}), dtype=float)
    except Exception as error:
        raise PlotCodeError(describe(error), node.lineno) from error
    if values.ndim != 1:
        raise PlotCodeError("A column must be a one-dimensional array", node.lineno)
    return values


def missing_columns(code):
    tree = parse(code)
    loaded = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Load)
        and COLUMN_NAME.fullmatch(node.id)
    }
    return sorted(loaded - stored_names(tree), key=lambda name: (len(name), name))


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
    variables = {"np": np, "fig": figure, "ax": axes, "theme": theme}
    for name, values in (columns or {}).items():
        variables[name] = values.copy()

    try:
        exec(compile(code, CODE_NAME, "exec"), variables)
    except SyntaxError as error:
        raise PlotCodeError(f"SyntaxError: {error.msg}", error.lineno) from error
    except (Exception, SystemExit) as error:
        raise PlotCodeError(describe(error), error_line(error)) from error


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
        SCRIPT_IMPORTS,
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
