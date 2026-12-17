import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .dataset import Dataset
from .fitting import MODELS, FitResult
from .formulas import calculation_order, is_column_name, split_key
from .plot_code import generate_plot_code

PROJECT_SUFFIX = ".uwr"
PROJECT_FORMAT = "origin-uwr"
PROJECT_VERSION = 1


class ProjectError(ValueError):
    pass


@dataclass
class PlotState:
    title: str
    theme: dict
    settings: dict | None = None
    body: str = ""
    generated_body: str = ""
    names: list[str] = field(default_factory=list)
    plotted_names: list[str] = field(default_factory=list)
    fit_result: FitResult | None = None
    fit_columns: dict[str, np.ndarray] | None = None


@dataclass
class Project:
    dataset: Dataset
    formulas: dict[str, str] = field(default_factory=dict)
    script: str = ""
    plots: list[PlotState] = field(default_factory=list)
    current_plot: int = 0


    @property
    def has_code(self):
        default = generate_plot_code()
        return bool(self.formulas) or any(
            code != default
            for plot in self.plots
            for code in (plot.body, plot.generated_body)
        )


def write_project(path, project):
    text = project_to_json(project)
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)
    return text


def project_to_json(project):
    dataset = project.dataset
    data = {
        "format": PROJECT_FORMAT,
        "version": PROJECT_VERSION,
        "table": {
            "titles": dataset.header,
            "rows": dataset.rows,
            "delimiter": dataset.delimiter,
            "formulas": project.formulas,
        },
        "script": project.script,
        "plots": [plot_to_dict(plot) for plot in project.plots],
        "current_plot": project.current_plot,
    }
    return json.dumps(data, ensure_ascii=False, allow_nan=False)


def project_from_json(text):
    try:
        data = json.loads(text)
        if data["format"] != PROJECT_FORMAT:
            raise ProjectError("This is not an Origin UWr project")
        if data["version"] > PROJECT_VERSION:
            raise ProjectError("This project was saved by a newer version of the app")
        return project_from_dict(data)
    except ProjectError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError) as error:
        raise ProjectError("The project file is damaged or has a wrong format") from error


def project_from_dict(data):
    table = data["table"]
    dataset = Dataset(
        header=[as_text(title) for title in table["titles"]],
        rows=[[as_text(cell) for cell in row] for row in table["rows"]],
        delimiter=as_text(table["delimiter"]),
    )
    plots = [plot_from_dict(plot) for plot in data["plots"]]
    return Project(
        dataset=dataset,
        formulas=check_formulas(table["formulas"]),
        script=as_text(data["script"]),
        plots=plots,
        current_plot=min(max(int(data["current_plot"]), 0), max(len(plots) - 1, 0)),
    )


def check_formulas(formulas):
    for key, formula in formulas.items():
        as_text(formula)
        check_names([split_key(key)[0]])
    calculation_order(formulas)
    return dict(formulas)


def as_text(value):
    if not isinstance(value, str):
        raise TypeError(f"Expected text, got {type(value).__name__}")
    return value


def check_names(names):
    for name in names:
        if not is_column_name(name):
            raise ValueError(f"Wrong column name {name}")
    return list(names)


def plot_to_dict(plot):
    return {
        "title": plot.title,
        "theme": plot.theme,
        "settings": plot.settings,
        "body": plot.body,
        "generated_body": plot.generated_body,
        "names": plot.names,
        "plotted_names": plot.plotted_names,
        "fit": fit_to_dict(plot) if plot.fit_result is not None else None,
    }


def plot_from_dict(data):
    result, columns = None, None
    if data["fit"] is not None:
        result, columns = fit_from_dict(data["fit"])
    return PlotState(
        title=as_text(data["title"]),
        theme=dict(data["theme"]),
        settings=None if data["settings"] is None else dict(data["settings"]),
        body=as_text(data["body"]),
        generated_body=as_text(data["generated_body"]),
        names=check_names(data["names"]),
        plotted_names=check_names(data["plotted_names"]),
        fit_result=result,
        fit_columns=columns,
    )


def fit_to_dict(plot):
    result = plot.fit_result
    return {
        "model": result.model.name,
        "parameters": to_list(result.parameters),
        "errors": to_list(result.errors),
        "r_squared": to_number(result.r_squared),
        "chi_squared": to_number(result.chi_squared),
        "degrees_of_freedom": result.degrees_of_freedom,
        "weighting": result.weighting,
        "columns": {name: to_list(values) for name, values in plot.fit_columns.items()},
    }


def fit_from_dict(data):
    result = FitResult(
        model=MODELS[data["model"]],
        parameters=to_array(data["parameters"]),
        errors=to_array(data["errors"]),
        r_squared=float(to_array([data["r_squared"]])[0]),
        chi_squared=None if data["chi_squared"] is None else float(data["chi_squared"]),
        degrees_of_freedom=int(data["degrees_of_freedom"]),
        weighting=as_text(data["weighting"]),
    )
    count = len(result.model.parameter_names)
    if len(result.parameters) != count or len(result.errors) != count:
        raise ValueError("Wrong number of fit parameters")
    return result, {name: to_array(values) for name, values in data["columns"].items()}


def to_number(value):
    if value is None or math.isnan(value):
        return None
    value = float(value)
    return value if math.isfinite(value) else str(value)


def to_list(values):
    return [to_number(value) for value in values]


def to_array(values):
    return np.array(
        [math.nan if value is None else float(value) for value in values], dtype=float
    )
