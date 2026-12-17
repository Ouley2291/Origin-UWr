import ast
from dataclasses import dataclass

import numpy as np

from .formulas import is_column_name, sort_names, split_key
from .plot_calls import call_title
from .plot_code import (
    array_code,
    assigned_name,
    blank_lines,
    constant_column,
    first_assignments,
    is_formula,
    parse,
    remove_lines,
    statement_lines,
    stored_names,
)


@dataclass
class ScriptParts:
    columns: dict[str, np.ndarray]
    formulas: dict[str, str]
    body: str
    runnable: str


def project_code(columns, formulas):
    lines = [
        array_code(name, values)
        for name, values in columns.items()
        if name not in formulas
    ]
    names = sort_names(key for key in formulas if split_key(key)[1] is None)
    cells = sort_names(key for key in formulas if split_key(key)[1] is not None)
    lines += [f"{key} = {formulas[key]}\n" for key in [*names, *cells]]
    return "".join(lines) + "\n" if lines else ""


def split_script(code, names, formulas, look_up):
    tree = parse(code)
    first = first_assignments(tree)
    columns = {}
    found = {}
    nodes = []
    changed = set()
    is_leading = True

    for node in tree.body:
        key = assigned_key(node)
        if first.get(key) is node:
            is_known = key in names or key in formulas
            values = None
            if is_known or is_leading:
                values = constant_column(key, node, names, look_up)
            if values is not None:
                columns[key] = values
                nodes.append(node)
                continue
            if (key in formulas or is_leading) and is_formula(
                key, node, changed, columns, look_up
            ):
                found[key] = ast.unparse(node.value)
                nodes.append(node)
                continue
        elif key in formulas and key not in found and split_key(key)[1] is not None:
            found[key] = ast.unparse(node.value)
            nodes.append(node)
            continue

        changed |= stored_names(node) | item_names(node)
        is_leading = is_leading and keeps_data(node)

    used_lines = statement_lines(tree, nodes)
    return ScriptParts(
        columns, found, remove_lines(code, used_lines), blank_lines(code, used_lines)
    )


def keeps_data(node):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return True
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Call)
        and call_title(node.value) is not None
    )


def remove_project_lines(code, names, formulas):
    tree = parse(code)
    first = first_assignments(tree)
    nodes = [first[name] for name in first if name in names or name in formulas]
    cells = set()
    for node in tree.body:
        key = assigned_key(node)
        if key in formulas and not is_column_name(key) and key not in cells:
            cells.add(key)
            nodes.append(node)
    return remove_lines(code, statement_lines(tree, nodes))


def assigned_key(node):
    name = assigned_name(node)
    if name is not None:
        return name
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = ast.unparse(node.targets[0])
        if split_key(target)[1] is not None:
            return target
    return None


def item_names(tree):
    return {
        node.value.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Subscript)
        and isinstance(node.ctx, ast.Store)
        and isinstance(node.value, ast.Name)
    }
