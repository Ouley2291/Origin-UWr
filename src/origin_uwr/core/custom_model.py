import ast
import itertools
import re

import numpy as np

from .fitting import MODELS, FitModel, run_curve_fit
from .formulas import expression_names, is_column_name
from .libraries import LIBRARIES

NUMPY_NAMES = {
    "arccos",
    "arcsin",
    "arctan",
    "cos",
    "cosh",
    "exp",
    "log",
    "log10",
    "pi",
    "sin",
    "sinh",
    "sqrt",
    "tan",
    "tanh",
}
RESERVED_NAMES = {
    "ax",
    "ax_residuals",
    "fig",
    "fitted",
    "grid",
    "plt",
    "residuals",
    "theme",
    "valid",
    "x_errors",
    "x_fit",
    "y_errors",
    "y_fit",
}
NUMBERED_NAME = re.compile(r"(x|y|valid|x_errors|y_errors)_\d+")
CODE_NAME = "<model>"
SAMPLE_COUNT = 1500
BEST_SAMPLES = 20
LINEARITY_CHECKS = 40
SIMILAR_MISFIT = 1.02
NEGLIGIBLE_MISFIT = 1e-12
TOLERANCE = 1e-9


def find_model(name):
    return MODELS.get(name) or custom_model(name)


def custom_model(text):
    expression = parse_model(text)
    names = expression_names(expression) - NUMPY_NAMES
    if "y" in names:
        raise ValueError("The model cannot use y, write only the part after y =")
    if "x" not in names:
        raise ValueError(
            f"Unknown model '{text.strip()}'. Use {', '.join(MODELS)} "
            "or a formula with x, for example a * np.exp(-x / t) + c"
        )

    parameters = parameter_order(expression, names)
    if not parameters:
        raise ValueError("The model needs parameters to fit, for example a * x + b")

    function = model_function(expression, parameters)
    variables = tuple(code_variable(name) for name in parameters)
    name = ast.unparse(expression)
    return FitModel(
        name=name,
        formula=name,
        function=function,
        parameter_names=parameters,
        expression=model_code(
            name, {"x": "x_fit", **dict(zip(parameters, variables, strict=True))}
        ),
        initial_guess=lambda x, y: guess_parameters(function, len(parameters), x, y),
        variables=variables,
    )


def parse_model(text):
    text = re.sub(r"^\s*y\s*=(?!=)", "", text).strip()
    if not text:
        raise ValueError("Write a model, for example a * np.exp(-x / t) + c")
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as error:
        raise ValueError(f"'{text}' is not a valid model") from error
    if any(isinstance(node, ast.BitXor) for node in ast.walk(tree)):
        raise ValueError("Use ** for powers, for example x**2")
    return tree.body


def parameter_order(expression, names):
    nodes = [node for node in ast.walk(expression) if isinstance(node, ast.Name)]
    nodes.sort(key=lambda node: (node.lineno, node.col_offset))
    ordered = dict.fromkeys(node.id for node in nodes if node.id in names)
    return tuple(name for name in ordered if name != "x")


def code_variable(name):
    is_taken = (
        is_column_name(name) or name in RESERVED_NAMES or NUMBERED_NAME.fullmatch(name)
    )
    return f"{name}_value" if is_taken else name


def model_code(text, names):
    expression = ast.parse(text, mode="eval").body
    for node in ast.walk(expression):
        if isinstance(node, ast.Name):
            default = f"np.{node.id}" if node.id in NUMPY_NAMES else node.id
            node.id = names.get(node.id, default)
    return ast.unparse(expression)


def model_function(expression, parameters):
    text = model_code(ast.unparse(expression), {})
    code = compile(text, CODE_NAME, "eval")

    def function(x, *values):
        x = np.asarray(x, dtype=float)
        variables = dict(zip(parameters, values, strict=True))
        try:
            with np.errstate(all="ignore"):
                result = np.asarray(eval(code, {**LIBRARIES, "x": x, **variables}))
            return np.broadcast_to(result.astype(float, casting="safe"), x.shape)
        except Exception as error:
            raise ValueError(model_error(error, text)) from error

    return function


def model_error(error, text):
    message = f"The model cannot be calculated\n{type(error).__name__}: {error}"
    if "math." in text:
        message += "\nUse np instead of math, for example np.exp(x)"
    return message


def guess_parameters(function, count, x, y):
    linear = linear_parameters(function, count, x, y)
    best = []
    for values in random_parameters(count, x, y):
        with np.errstate(all="ignore"):
            values = solve_linear(function, values, linear, x, y)
            misfit = squared_error(function, values, x, y)
        if np.isfinite(misfit):
            best.append((misfit, tuple(values)))
        if len(linear) == count:
            break
    if not best:
        raise ValueError("The model gives no numbers for this data")

    best.sort()
    return refine(function, best[:BEST_SAMPLES], x, y)


def refine(function, starts, x, y):
    found = [(misfit, np.array(values)) for misfit, values in starts]
    for _, start in starts:
        try:
            values, _ = run_curve_fit("", function, x, y, start, None)
        except ValueError:
            continue
        misfit = squared_error(function, values, x, y)
        if np.isfinite(misfit):
            found.append((misfit, values))

    best = min(misfit for misfit, _ in found)
    limit = best * SIMILAR_MISFIT + NEGLIGIBLE_MISFIT * np.sum(y**2)
    similar = [values for misfit, values in found if misfit <= limit]
    return list(min(similar, key=parameter_size))


def parameter_size(values):
    return np.sum(np.abs(values)) * (1 + 0.01 * np.sum(np.array(values) < 0))


def squared_error(function, values, x, y):
    with np.errstate(all="ignore"):
        return float(np.sum((function(x, *values) - y) ** 2))


def random_parameters(count, x, y):
    rng = np.random.default_rng(seed=0)
    width = np.ptp(x) or 1.0
    height = np.ptp(y) or 1.0
    for _ in range(SAMPLE_COUNT):
        size = 10 ** rng.uniform(-1.5, 1.5, count)
        sign = rng.choice([1, 1, -1], count)
        scales = np.array(
            [
                size * sign,
                size * sign * width,
                size * sign / width,
                size * sign * height,
                rng.uniform(x.min(), x.max(), count),
            ]
        )
        yield scales[rng.integers(len(scales), size=count), np.arange(count)]


def linear_parameters(function, count, x, y):
    linear = []
    for index in range(count):
        if is_linear(function, count, [*linear, index], x, y):
            linear.append(index)
    return linear


def is_linear(function, count, indices, x, y):
    rng = np.random.default_rng(seed=1)
    checked = False
    for first in itertools.islice(random_parameters(count, x, y), LINEARITY_CHECKS):
        second = first.copy()
        second[indices] *= rng.uniform(0.3, 3, len(indices))
        values = [function(x, *p) for p in (first, second, (first + second) / 2)]
        finite = np.all(np.isfinite(values), axis=0)
        if not finite.any():
            continue
        checked = True
        left, right, middle = (value[finite] for value in values)
        size = np.maximum(np.abs(left) + np.abs(right), 1e-300)
        if np.any(np.abs((left + right) / 2 - middle) > TOLERANCE * size):
            return False
    return checked


def solve_linear(function, values, linear, x, y):
    if not linear:
        return values
    values = values.copy()
    values[linear] = 0
    base = function(x, *values)
    columns = []
    for index in linear:
        values[index] = 1
        columns.append(function(x, *values) - base)
        values[index] = 0

    matrix = np.array(columns).T
    if not np.all(np.isfinite(matrix)) or not np.all(np.isfinite(base)):
        return values
    scale = np.max(np.abs(matrix), axis=0)
    scale[scale == 0] = 1
    values[linear] = np.linalg.lstsq(matrix / scale, y - base, rcond=None)[0] / scale
    return values
