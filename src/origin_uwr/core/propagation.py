import ast
import math

from .derivatives import (
    derivative,
    expression,
    is_number,
    multiply,
    number,
    power,
    replace_names,
)
from .formulas import FormulaError, expression_names, sort_names


def measured_formula(name, formulas):
    if name not in formulas:
        raise FormulaError(
            f"Column {name} has no formula. "
            f"Calculate it first, for example {name} = A * B"
        )
    formula = expression(formulas[name])
    while True:
        calculated = expression_names(formula) & formulas.keys()
        if not calculated:
            return formula
        formula = replace_names(
            formula, {key: expression(formulas[key]) for key in calculated}
        )


def measured_columns(name, formulas):
    return sort_names(expression_names(measured_formula(name, formulas)))


def propagation_formula(name, formulas, errors):
    formula = measured_formula(name, formulas)
    errors = {key: error for key, error in errors.items() if error is not None}
    if not errors:
        raise FormulaError("Give the uncertainty of at least one column")
    unknown = errors.keys() - expression_names(formula)
    if unknown:
        raise FormulaError(
            f"{name} does not depend on {', '.join(sort_names(unknown))}"
        )

    terms = []
    for key in sort_names(errors):
        slope = derivative(formula, key)
        if not is_number(slope, 0):
            terms.append(multiply(slope, error_node(key, errors[key])))
    if not terms:
        raise FormulaError(f"These uncertainties do not change {name}")
    return ast.unparse(keep_rows(combine(terms), formula))


def error_node(name, error):
    if isinstance(error, str):
        return expression(error)
    if math.isnan(error) or error <= 0:
        raise FormulaError(f"The uncertainty of {name} must be a positive number")
    return number(float(error))


def combine(terms):
    if len(terms) == 1:
        return call("np.abs", terms[0])
    total = power(terms[0], number(2))
    for term in terms[1:]:
        total = ast.BinOp(total, ast.Add(), power(term, number(2)))
    return call("np.sqrt", total)


def call(function, argument):
    return ast.Call(expression(function), [argument], [])


def keep_rows(result, formula):
    if expression_names(result):
        return result
    column = ast.Name(sort_names(expression_names(formula))[0])
    return ast.BinOp(ast.BinOp(number(0), ast.Mult(), column), ast.Add(), result)
