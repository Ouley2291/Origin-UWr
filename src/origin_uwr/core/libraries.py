import ast
import decimal
import fractions
import functools
import itertools
import math
import random
import statistics

import numpy as np
import scipy

LIBRARIES = {
    "decimal": decimal,
    "fractions": fractions,
    "functools": functools,
    "itertools": itertools,
    "math": math,
    "np": np,
    "numpy": np,
    "random": random,
    "scipy": scipy,
    "statistics": statistics,
}

FUNCTIONS = {
    "abs",
    "all",
    "any",
    "bool",
    "complex",
    "divmod",
    "enumerate",
    "filter",
    "float",
    "int",
    "len",
    "list",
    "map",
    "max",
    "min",
    "pow",
    "range",
    "reversed",
    "round",
    "set",
    "sorted",
    "sum",
    "tuple",
    "zip",
}

KNOWN_NAMES = LIBRARIES.keys() | FUNCTIONS


def import_lines(code):
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError):
        return ""
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    used = sorted((names & LIBRARIES.keys()) - {"np"})
    return "".join(f"import {name}\n" for name in used)
