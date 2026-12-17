import json
import math
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .custom_model import find_model
from .dataset import Dataset
from .fitting import FitResult, PlotFit
from .formulas import calculation_order, is_column_name, split_key
from .plot_code import generate_plot_code
from .table_files import unique_name

PROJECT_SUFFIX = ".uwr"
PROJECT_FORMAT = "origin-uwr"
PROJECT_VERSION = 3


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
    fits: dict[int, PlotFit] = field(default_factory=dict)
    sheet: int = 0


@dataclass
class Sheet:
    name: str = "Sheet1"
    dataset: Dataset = field(default_factory=Dataset)
    formulas: dict[str, str] = field(default_factory=dict)
    script: str = ""


@dataclass
class Project:
    sheets: list[Sheet] = field(default_factory=lambda: [Sheet()])
    plots: list[PlotState] = field(default_factory=list)
    current_plot: int = 0
    current_sheet: int = 0


    @property
    def has_code(self):
        default = generate_plot_code()
        has_formulas = any(sheet.formulas for sheet in self.sheets)
        return has_formulas or any(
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
    data = {
        "format": PROJECT_FORMAT,
        "version": PROJECT_VERSION,
        "sheets": [sheet_to_dict(sheet) for sheet in project.sheets],
        "current_sheet": project.current_sheet,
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
    if data["version"] == 1:
        data = {**data, "sheets": [{**data, "name": "Sheet1"}], "current_sheet": 0}
    sheets = []
    for values in data["sheets"]:
        sheets.append(sheet_from_dict(values, [sheet.name for sheet in sheets]))
    if not sheets:
        raise ValueError("A project needs a sheet")

    plots = [plot_from_dict(plot, len(sheets)) for plot in data["plots"]]
    return Project(
        sheets=sheets,
        plots=plots,
        current_plot=limited_index(data["current_plot"], plots),
        current_sheet=limited_index(data["current_sheet"], sheets),
    )


def limited_index(value, items):
    return min(max(int(value), 0), max(len(items) - 1, 0))


def sheet_to_dict(sheet):
    return {
        "name": sheet.name,
        "table": {
            "titles": sheet.dataset.header,
            "rows": sheet.dataset.rows,
            "delimiter": sheet.dataset.delimiter,
            "formulas": sheet.formulas,
        },
        "script": sheet.script,
    }


def sheet_from_dict(data, used_names):
    table = data["table"]
    return Sheet(
        name=unique_name(as_text(data["name"]), used_names),
        dataset=Dataset(
            header=[as_text(title) for title in table["titles"]],
            rows=[[as_text(cell) for cell in row] for row in table["rows"]],
            delimiter=as_text(table["delimiter"]),
        ),
        formulas=check_formulas(table["formulas"]),
        script=as_text(data["script"]),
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
        "sheet": plot.sheet,
        "theme": plot.theme,
        "settings": plot.settings,
        "body": plot.body,
        "generated_body": plot.generated_body,
        "names": plot.names,
        "plotted_names": plot.plotted_names,
        "fits": [fit_to_dict(index, fit) for index, fit in plot.fits.items()],
    }


def with_fit_list(data):
    if "fits" in data:
        return data
    if data["fit"] is None:
        return {**data, "fits": []}

    settings, index = data["settings"], 0
    if settings is not None:
        index = int(settings.get("fitted", 0))
        series = [dict(item) for item in settings.get("series", [settings])]
        series[index]["fit"] = {
            "model": data["fit"]["model"],
            "x_range": data["fit"].get("x_range"),
        }
        settings = {"residuals": False, **settings, "series": series}
    return {**data, "settings": settings, "fits": [{**data["fit"], "series": index}]}


def plot_from_dict(data, sheet_count):
    sheet = int(data.get("sheet", 0))
    if sheet not in range(sheet_count):
        raise ValueError("Wrong sheet of a plot")
    data = with_fit_list(data)
    return PlotState(
        title=as_text(data["title"]),
        theme=dict(data["theme"]),
        settings=None if data["settings"] is None else dict(data["settings"]),
        body=as_text(data["body"]),
        generated_body=as_text(data["generated_body"]),
        names=check_names(data["names"]),
        plotted_names=check_names(data["plotted_names"]),
        fits={int(fit["series"]): fit_from_dict(fit) for fit in data["fits"]},
        sheet=sheet,
    )


def fit_to_dict(index, fit):
    result = fit.result
    return {
        "series": index,
        "model": result.model.name,
        "parameters": to_list(result.parameters),
        "errors": to_list(result.errors),
        "r_squared": to_number(result.r_squared),
        "chi_squared": to_number(result.chi_squared),
        "degrees_of_freedom": result.degrees_of_freedom,
        "weighting": result.weighting,
        "x_range": result.x_range,
        "columns": {name: to_list(values) for name, values in fit.columns.items()},
    }


def fit_from_dict(data):
    result = FitResult(
        model=find_model(as_text(data["model"])),
        parameters=to_array(data["parameters"]),
        errors=to_array(data["errors"]),
        r_squared=float(to_array([data["r_squared"]])[0]),
        chi_squared=None if data["chi_squared"] is None else float(data["chi_squared"]),
        degrees_of_freedom=int(data["degrees_of_freedom"]),
        weighting=as_text(data["weighting"]),
        x_range=read_range(data.get("x_range")),
    )
    count = len(result.model.parameter_names)
    if len(result.parameters) != count or len(result.errors) != count:
        raise ValueError("Wrong number of fit parameters")
    columns = {name: to_array(values) for name, values in data["columns"].items()}
    return PlotFit(result, columns)


def read_range(values):
    if values is None:
        return None
    low, high = (None if value is None else float(value) for value in values)
    return low, high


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
