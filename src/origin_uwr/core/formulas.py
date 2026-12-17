import ast
import math
import re

import numpy as np

from .columns import align_columns, parse_number
from .libraries import KNOWN_NAMES, LIBRARIES

COLUMN_NAME = re.compile(r"[A-Z]{1,2}")
SIGNIFICANT_DIGITS = 12
CELL_KEY = re.compile(r"([A-Z]{1,2})\[(\d+)\]")
PLAIN_TEXT = re.compile(
    r"\d{1,4}([-/])\d{1,2}\1\d{1,4}"
    r"|[A-Z]{1,2}-\w+"
)


class FormulaError(ValueError):
    pass


def is_column_name(name):
    return COLUMN_NAME.fullmatch(name) is not None


def normalize_formula(text):
    try:
        return ast.unparse(ast.parse(text.strip(), mode="eval"))
    except (SyntaxError, ValueError, RecursionError) as error:
        raise FormulaError(f"'{text.strip()}' is not a valid formula") from error


def expression_names(node):
    loaded = set()
    local = set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name):
            (loaded if isinstance(child.ctx, ast.Load) else local).add(child.id)
        elif isinstance(child, ast.arg):
            local.add(child.arg)
    return loaded - local - KNOWN_NAMES


def cell_key(name, row):
    return f"{name}[{row}]"


def split_key(key):
    match = CELL_KEY.fullmatch(key)
    if match is None:
        return key, None
    return match.group(1), int(match.group(2))


def formula_inputs(formula):
    names = expression_names(ast.parse(formula, mode="eval"))
    for name in sorted(names):
        if not is_column_name(name):
            raise FormulaError(unknown_name_message(name))
    return names


def unknown_name_message(name):
    if hasattr(math, name):
        return f"Unknown name '{name}', did you mean math.{name} or np.{name}?"
    return (
        f"Unknown name '{name}'. Use column letters and libraries: "
        f"{', '.join(sorted(LIBRARIES))}"
    )


def with_inputs(names, formulas):
    found = set()
    waiting = list(names)
    while waiting:
        name = waiting.pop()
        if name in found:
            continue
        found.add(name)
        if name in formulas:
            waiting += formula_inputs(formulas[name])
    return sort_names(found)


def sort_names(names):
    return sorted(names, key=lambda name: (len(name), name))


def formula_dependencies(formula):
    found = []
    waiting = [ast.parse(formula, mode="eval").body]
    while waiting:
        node = waiting.pop()
        if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name):
            rows = fixed_rows(node.slice)
            if rows is not None and is_column_name(node.value.id):
                found.append((node.value.id, rows))
                continue
        if isinstance(node, ast.Name) and is_column_name(node.id):
            found.append((node.id, None))
        waiting += ast.iter_child_nodes(node)
    return found


def fixed_rows(node):
    if isinstance(node, ast.Slice):
        start = 0 if node.lower is None else row_number(node.lower)
        stop = None if node.upper is None else row_number(node.upper)
        if node.step is not None or start is None or stop is None:
            return None
        return range(start, stop)
    row = row_number(node)
    return None if row is None else range(row, row + 1)


def row_number(node):
    if isinstance(node, ast.Constant) and type(node.value) is int:
        return node.value
    return None


def calculation_order(formulas):
    cell_rows = {}
    for key in formulas:
        name, row = split_key(key)
        if row is not None:
            cell_rows.setdefault(name, []).append(row)

    order = []
    finished = set()
    open_keys = set()
    waiting = [(key, False) for key in reversed(sort_names(formulas))]
    while waiting:
        key, is_ready = waiting.pop()
        if is_ready:
            open_keys.discard(key)
            finished.add(key)
            order.append(key)
            continue
        if key in finished:
            continue
        if key in open_keys:
            raise FormulaError(f"{describe_key(key)} depends on itself")
        open_keys.add(key)
        waiting.append((key, True))
        waiting += [
            (source, False)
            for source in source_keys(formulas[key], formulas, cell_rows)
            if source not in finished
        ]
    return order


def source_keys(formula, formulas, cell_rows):
    keys = set()
    for name, rows in formula_dependencies(formula):
        if name in formulas:
            keys.add(name)
        for row in cell_rows.get(name, ()):
            if rows is None or row in rows:
                keys.add(cell_key(name, row))
    return reversed(sort_names(keys))


def describe_key(key):
    return f"Column {key}" if split_key(key)[1] is None else f"Cell {key}"


def evaluate_formula(formula, columns):
    inputs = {}
    for name in formula_inputs(formula):
        if name not in columns:
            raise FormulaError(f"There is no column {name}")
        inputs[name] = columns[name]

    inputs = extend_columns(align_columns(inputs), last_row(formula) + 1)
    try:
        with np.errstate(all="ignore"):
            return eval(formula, {**LIBRARIES, **inputs})
    except Exception as error:
        raise FormulaError(evaluation_message(formula, error)) from error


def evaluation_message(formula, error):
    message = f"{type(error).__name__}: {error}"
    if isinstance(error, TypeError) and "math." in formula:
        message += "\nFor whole columns use np, for example np.sqrt(A)"
    return message


def last_row(formula):
    rows = [rows for _, rows in formula_dependencies(formula) if rows is not None]
    return max([-1, *(single[0] for single in rows if len(single) == 1)])


def extend_columns(columns, length):
    return {
        name: np.append(values, np.full(max(length - len(values), 0), np.nan))
        for name, values in columns.items()
    }


def calculate(formula, columns):
    result = as_series(evaluate_formula(formula, columns))
    if result is None:
        raise FormulaError("The formula must give one number for each row")
    return round_significant(result)


def round_significant(values):
    return np.array(
        [float(f"{value:.{SIGNIFICANT_DIGITS}g}") for value in values], dtype=float
    )


def as_series(value):
    try:
        values = np.array(value)
        if values.ndim != 1 or np.iscomplexobj(values):
            return None
        return values.astype(float)
    except (TypeError, ValueError):
        return None


def calculate_all(formulas, columns):
    results = dict(columns)
    for name in calculation_order(formulas):
        results[name] = calculate(formulas[name], results)
    return results


def calculate_cell(formula, columns):
    result = evaluate_formula(formula, columns)
    if np.ndim(result) == 1:
        raise FormulaError(
            "A cell needs a single number, for example A[0] * B[0]. "
            f"To calculate a whole column write C = {formula}"
        )
    series = as_series([result])
    if series is None or len(series) != 1:
        raise FormulaError("A cell formula must give a number")
    return round_significant(series)[0]


def calculate_sheet(formulas, columns):
    columns = {name: values.copy() for name, values in columns.items()}
    results = {}
    for key in calculation_order(formulas):
        name, row = split_key(key)
        try:
            if row is None:
                results[key] = calculate(formulas[key], columns)
                columns[name] = results[key]
            else:
                results[key] = calculate_cell(formulas[key], columns)
                columns[name][row] = results[key]
        except FormulaError as error:
            results[key] = error
            columns[name][slice(None) if row is None else row] = np.nan
    return results


def parse_entry(text):
    stripped = text.strip()
    if stripped.startswith("="):
        return None, normalize_formula(stripped[1:])
    if not math.isnan(parse_number(stripped)) or PLAIN_TEXT.fullmatch(stripped):
        return None, None

    try:
        tree = ast.parse(stripped)
    except (SyntaxError, ValueError, RecursionError):
        return None, None
    if len(tree.body) != 1:
        return None, None

    node = tree.body[0]
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = ast.unparse(node.targets[0])
        is_cell = split_key(target)[1] is not None
        if is_cell or (is_column_name(target) and is_column_code(node.value)):
            return target, ast.unparse(node.value)
    if isinstance(node, ast.Expr) and is_calculation(node.value):
        return None, ast.unparse(node.value)
    return None, None


def is_column_code(expression):
    return any(
        isinstance(node, ast.Name)
        and (is_column_name(node.id) or node.id in LIBRARIES)
        for node in ast.walk(expression)
    )


def is_calculation(expression):
    if not isinstance(expression, (ast.BinOp, ast.Call, ast.Subscript, ast.Attribute)):
        is_negative = isinstance(expression, ast.UnaryOp)
        return is_negative and is_calculation(expression.operand)
    return all(
        is_column_name(name) or hasattr(math, name)
        for name in expression_names(expression)
    )


def is_constant_entry(formula):
    try:
        ast.literal_eval(formula)
    except (ValueError, TypeError, SyntaxError):
        return False
    return True
