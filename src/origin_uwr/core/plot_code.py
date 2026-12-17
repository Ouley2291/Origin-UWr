import math
import textwrap

import numpy as np

CODE_NAME = "<plot code>"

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

    parts = [GRID_CODE, data_code(data, style or {}), labels_code(data)]
    if result is not None:
        parts.append(fit_code(result))
    return "\n".join(parts)


def data_code(data, style):
    has_errors = data.x_errors is not None or data.y_errors is not None
    arguments = ["x", "y"]
    if has_errors:
        arguments += [
            "xerr=x_errors",
            "yerr=y_errors",
            "elinewidth=theme.data_line_width",
            "capsize=3",
        ]
    arguments += [
        "color=theme.data_color",
        "linewidth=theme.data_line_width",
        "markersize=theme.marker_size",
        *(f"{name}={value!r}" for name, value in style.items()),
        "label='Data'",
    ]
    return call_code("ax.errorbar" if has_errors else "ax.plot", arguments)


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
    return repr(value) if math.isfinite(value) else f"float('{value}')"


def run_plot_code(code, figure, axes, theme, data=None):
    variables = {"np": np, "fig": figure, "ax": axes, "theme": theme}
    if data is not None:
        variables.update(
            x=data.x.copy(),
            y=data.y.copy(),
            x_errors=copy_or_none(data.x_errors),
            y_errors=copy_or_none(data.y_errors),
        )

    try:
        exec(compile(code, CODE_NAME, "exec"), variables)
    except SyntaxError as error:
        raise PlotCodeError(f"SyntaxError: {error.msg}", error.lineno) from error
    except (Exception, SystemExit) as error:
        raise PlotCodeError(describe(error), error_line(error)) from error


def copy_or_none(values):
    return None if values is None else values.copy()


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


def standalone_script(code, rc, theme_values, data=None):
    parts = [
        SCRIPT_IMPORTS,
        f"plt.rcParams.update({dict_code(rc)})\n",
        f"theme = SimpleNamespace(**{dict_code(theme_values)})\n",
    ]
    if data is not None:
        parts.append(
            array_code("x", data.x)
            + array_code("y", data.y)
            + array_code("x_errors", data.x_errors)
            + array_code("y_errors", data.y_errors)
        )
    parts += [
        "fig, ax = plt.subplots(layout='constrained')\n",
        code.rstrip() + "\n",
        "plt.show()\n",
    ]
    return "\n".join(parts)


def dict_code(values):
    lines = "".join(f"    {name!r}: {value!r},\n" for name, value in values.items())
    return f"{{\n{lines}}}"


def array_code(name, values):
    if values is None:
        return f"{name} = None\n"
    numbers = textwrap.fill(
        ", ".join(number_code(value) for value in values),
        width=84,
        initial_indent="    ",
        subsequent_indent="    ",
        break_on_hyphens=False,
    )
    return f"{name} = np.array([\n{numbers}\n])\n"
