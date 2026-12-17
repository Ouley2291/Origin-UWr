import ast
import re

import numpy as np

from .columns import align_columns

COLUMN_NAME = re.compile(r"[A-Z]{1,2}")
SIGNIFICANT_DIGITS = 12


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
    return {
        child.id for child in ast.walk(node) if isinstance(child, ast.Name)
    } - {"np"}


def formula_inputs(formula):
    names = expression_names(ast.parse(formula, mode="eval"))
    for name in sorted(names):
        if not is_column_name(name):
            raise FormulaError(f"Unknown name '{name}', use column letters and np")
    return names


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


def calculation_order(formulas):
    order = []
    open_names = set()

    def visit(name):
        if name in order or name not in formulas:
            return
        if name in open_names:
            raise FormulaError(f"Column {name} depends on itself")
        open_names.add(name)
        for source in sort_names(formula_inputs(formulas[name])):
            visit(source)
        order.append(name)

    for name in sort_names(formulas):
        visit(name)
    return order


def evaluate_formula(formula, columns):
    inputs = {}
    for name in formula_inputs(formula):
        if name not in columns:
            raise FormulaError(f"There is no column {name}")
        inputs[name] = columns[name]

    try:
        with np.errstate(all="ignore"):
            return eval(formula, {"np": np, **align_columns(inputs)})
    except Exception as error:
        raise FormulaError(f"{type(error).__name__}: {error}") from error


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
