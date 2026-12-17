import ast
import contextlib
import io
from dataclasses import dataclass

from .plot_code import CODE_NAME, PlotCodeError, describe, error_line, parse


@dataclass
class ScriptResult:
    output: str
    error: PlotCodeError | None = None


def run_script(code, variables):
    output = io.StringIO()
    error = None
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        try:
            execute(parse(code), variables)
        except PlotCodeError as caught:
            error = caught
    return ScriptResult(output.getvalue(), error)


def execute(tree, variables):
    try:
        execute_statements(tree, variables)
    except (Exception, SystemExit) as error:
        raise PlotCodeError(describe(error), error_line(error)) from error


def execute_statements(tree, variables):
    last = None
    if tree.body and isinstance(tree.body[-1], ast.Expr):
        last = ast.Expression(tree.body.pop().value)

    exec(compile(tree, CODE_NAME, "exec"), variables)
    if last is not None:
        value = eval(compile(last, CODE_NAME, "eval"), variables)
        if value is not None:
            print(repr(value))
