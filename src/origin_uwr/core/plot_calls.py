import ast

from .formulas import is_column_name

PLOT_FUNCTIONS = {"plot", "fit"}


def default_plot_title(x, y):
    return f"{joined_names(y)} vs {joined_names(x)}"


def joined_names(names):
    if isinstance(names, str):
        return names
    return ", ".join(dict.fromkeys(names))


def plot_call(
    x,
    y,
    style,
    model=None,
    x_error=None,
    y_error=None,
    title=None,
    series=0,
    x_range=None,
    residuals=False,
):
    arguments = [argument_code(x, shared=True), argument_code(y)]
    if model is not None:
        arguments.append(repr(model))
    options = [("style", argument_code(style, repr, shared=True))]
    options += [
        (name, argument_code(error, shared=True))
        for name, error in (("x_error", x_error), ("y_error", y_error))
        if argument_code(error, shared=True) != "None"
    ]
    if model is not None:
        options += fit_options(series, x_range, residuals)
    if title is not None and title != default_plot_title(x, y):
        options.append(("title", repr(title)))

    arguments += [f"{name}={value}" for name, value in options]
    return f"{'plot' if model is None else 'fit'}({', '.join(arguments)})"


def argument_code(value, code=str, shared=False):
    if not isinstance(value, (list, tuple)):
        return code(value)
    items = [code(item) for item in value]
    if len(items) == 1 or (shared and len(set(items)) == 1):
        return items[0]
    return f"[{', '.join(items)}]"


def fit_options(series, x_range, residuals):
    options = []
    if series:
        options.append(("series", series))
    if x_range is not None:
        options.append(("x_range", tuple(x_range)))
    if residuals:
        options.append(("residuals", True))
    return options


def replace_plot_call(code, title, call, append=True):
    try:
        found = find_plot_call(code, title)
    except (SyntaxError, ValueError, RecursionError):
        is_present = call is None or call in code.split("\n")
        return append_line(code, call) if append and not is_present else code

    if found is None:
        return append_line(code, call) if append and call is not None else code
    statement, node = found
    if call is None:
        return remove_statement(code, statement)
    return replace_node(code, node, call)


def find_plot_call(code, title):
    for statement in ast.parse(code).body:
        if not isinstance(statement, (ast.Expr, ast.Assign)):
            continue
        node = statement.value
        if isinstance(node, ast.Call) and call_title(node) == title:
            return statement, node
    return None


def call_title(node):
    if not isinstance(node.func, ast.Name) or node.func.id not in PLOT_FUNCTIONS:
        return None
    options = {option.arg: option.value for option in node.keywords}
    if "title" in options:
        title = options["title"]
        return title.value if isinstance(title, ast.Constant) else None

    arguments = dict(zip(("x", "y"), node.args, strict=False))
    names = [column_argument({**options, **arguments}.get(key)) for key in ("x", "y")]
    return None if None in names else default_plot_title(*names)


def column_argument(node):
    if isinstance(node, (ast.List, ast.Tuple)):
        names = [column_argument(item) for item in node.elts]
        is_plain = names and all(isinstance(name, str) for name in names)
        return names if is_plain else None
    if isinstance(node, ast.Name):
        return node.id if is_column_name(node.id) else None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def append_line(code, line):
    if code and not code.endswith("\n"):
        code += "\n"
    return f"{code}{line}\n"


def remove_statement(code, statement):
    if not isinstance(statement, ast.Expr):
        return code
    start, end = node_position(code, statement)
    line_start = code.rfind("\n", 0, start) + 1
    line_end = code.find("\n", end)
    line_end = len(code) if line_end < 0 else line_end + 1
    if code[line_start:start].strip() or code[end:line_end].strip():
        return code
    return code[:line_start] + code[line_end:]


def replace_node(code, node, text):
    start, end = node_position(code, node)
    return code[:start] + text + code[end:]


def node_position(code, node):
    return (
        text_position(code, node.lineno, node.col_offset),
        text_position(code, node.end_lineno, node.end_col_offset),
    )


def text_position(code, line, byte_offset):
    lines = code.split("\n")
    before = sum(len(text) + 1 for text in lines[: line - 1])
    return before + len(lines[line - 1].encode("utf-8")[:byte_offset].decode("utf-8"))
