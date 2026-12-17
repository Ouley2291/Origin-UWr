import ast

from .formulas import FormulaError, expression_names

LIBRARY_NAMES = {"np", "numpy", "math"}
DERIVATIVES = {
    "abs": "np.sign(u)",
    "arccos": "-1 / np.sqrt(1 - u ** 2)",
    "arcsin": "1 / np.sqrt(1 - u ** 2)",
    "arctan": "1 / (1 + u ** 2)",
    "cos": "-np.sin(u)",
    "cosh": "np.sinh(u)",
    "deg2rad": "np.pi / 180",
    "exp": "np.exp(u)",
    "log": "1 / u",
    "log10": "1 / (u * np.log(10))",
    "log2": "1 / (u * np.log(2))",
    "rad2deg": "180 / np.pi",
    "radians": "np.pi / 180",
    "degrees": "180 / np.pi",
    "sin": "np.cos(u)",
    "sinh": "np.cosh(u)",
    "sqrt": "1 / (2 * np.sqrt(u))",
    "square": "2 * u",
    "tan": "1 / np.cos(u) ** 2",
    "tanh": "1 / np.cosh(u) ** 2",
}
SAME_FUNCTIONS = {
    "absolute": "abs",
    "acos": "arccos",
    "asin": "arcsin",
    "atan": "arctan",
    "fabs": "abs",
}


class Replacement(ast.NodeTransformer):
    def __init__(self, names):
        self.names = names


    def visit_Name(self, node):
        return self.names.get(node.id, node)


def expression(text):
    return ast.parse(text, mode="eval").body


def replace_names(node, names):
    copy = expression(ast.unparse(node))
    return expression(ast.unparse(Replacement(names).visit(copy)))


def derivative(node, name):
    if name not in expression_names(node):
        return number(0)
    if isinstance(node, ast.Name):
        return number(1)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return negative(derivative(node.operand, name))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return derivative(node.operand, name)
    if isinstance(node, ast.BinOp):
        return operation_derivative(node, name)
    if isinstance(node, ast.Call):
        return call_derivative(node, name)
    raise unsupported(node)


def operation_derivative(node, name):
    left, right = node.left, node.right
    d_left, d_right = derivative(left, name), derivative(right, name)

    if isinstance(node.op, ast.Add):
        return add(d_left, d_right)
    if isinstance(node.op, ast.Sub):
        return subtract(d_left, d_right)
    if isinstance(node.op, ast.Mult):
        return add(multiply(d_left, right), multiply(left, d_right))
    if isinstance(node.op, ast.Div):
        first = divide(d_left, right)
        second = divide(multiply(left, d_right), power(right, number(2)))
        return subtract(first, second)
    if isinstance(node.op, ast.Pow):
        return power_derivative(node, d_left, d_right)
    raise unsupported(node)


def power_derivative(node, d_left, d_right):
    base, exponent = node.left, node.right
    if is_number(exponent):
        lower = number(exponent.value - 1)
    else:
        lower = subtract(exponent, number(1))
    from_base = multiply(multiply(exponent, power(base, lower)), d_left)
    if is_number(d_right, 0):
        return from_base
    logarithm = replace_names(expression("np.log(u)"), {"u": base})
    return add(from_base, multiply(multiply(node, logarithm), d_right))


def call_derivative(node, name):
    function = function_name(node.func)
    function = SAME_FUNCTIONS.get(function, function)
    if function == "power" and len(node.args) == 2:
        return derivative(ast.BinOp(node.args[0], ast.Pow(), node.args[1]), name)
    if function not in DERIVATIVES or len(node.args) != 1 or node.keywords:
        raise unsupported(node)

    argument = node.args[0]
    outer = replace_names(expression(DERIVATIVES[function]), {"u": argument})
    return multiply(outer, derivative(argument, name))


def function_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if (
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id in LIBRARY_NAMES
    ):
        return node.attr
    return None


def unsupported(node):
    return FormulaError(
        f"Cannot propagate uncertainties through '{ast.unparse(node)}'. "
        "Use + - * / ** and functions like np.sqrt, np.exp, np.log or np.sin "
        "on whole columns"
    )


def number(value):
    return ast.Constant(value)


def is_number(node, value=None):
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, (int, float))
        and (value is None or node.value == value)
    )


def add(left, right):
    if is_number(left, 0):
        return right
    if is_number(right, 0):
        return left
    return ast.BinOp(left, ast.Add(), right)


def subtract(left, right):
    if is_number(right, 0):
        return left
    if is_number(left, 0):
        return negative(right)
    return ast.BinOp(left, ast.Sub(), right)


def multiply(left, right):
    if is_number(left, 0) or is_number(right, 0):
        return number(0)
    if is_number(left, 1):
        return right
    if is_number(right, 1):
        return left
    return ast.BinOp(left, ast.Mult(), right)


def divide(left, right):
    if is_number(left, 0) or is_number(right, 1):
        return left
    return ast.BinOp(left, ast.Div(), right)


def power(base, exponent):
    if is_number(exponent, 0):
        return number(1)
    if is_number(exponent, 1):
        return base
    return ast.BinOp(base, ast.Pow(), exponent)


def negative(node):
    if is_number(node, 0):
        return node
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return node.operand
    return ast.UnaryOp(ast.USub(), node)
