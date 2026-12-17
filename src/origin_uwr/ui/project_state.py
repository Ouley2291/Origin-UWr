import json
from dataclasses import asdict

from ..core import PlotState, Uncertainty
from .control_panel import PlotSettings
from .plot_canvas import PLOT_STYLES
from .plot_themes import APP_THEME, BUILT_IN_THEMES, CUSTOM_THEME_NAME, theme_from_json


def save_plot(panel, title):
    canvas = panel.canvas
    return PlotState(
        title=title,
        theme=asdict(canvas.plot_theme),
        settings=None if panel.settings is None else asdict(panel.settings),
        body=canvas.body,
        generated_body=canvas.generated_body,
        names=list(canvas.columns),
        plotted_names=sorted(canvas.plotted_names),
        fit_result=panel.fit_result,
        fit_columns=panel.fit_columns,
    )


def restore_plot(panel, state):
    panel.settings = read_settings(state.settings)
    panel.fit_result = state.fit_result
    panel.fit_columns = state.fit_columns
    panel.canvas.restore(state, read_theme(state.theme))


def read_theme(values):
    theme = BUILT_IN_THEMES.get(values.get("name"))
    if theme is not None:
        return theme
    return theme_from_json(json.dumps(values), APP_THEME).renamed(CUSTOM_THEME_NAME)


def read_settings(values):
    if values is None or values.get("style") not in PLOT_STYLES:
        return None
    try:
        return PlotSettings(
            x_column=int(values["x_column"]),
            y_column=int(values["y_column"]),
            x_error=read_uncertainty(values["x_error"]),
            y_error=read_uncertainty(values["y_error"]),
            style=values["style"],
        )
    except (KeyError, TypeError, ValueError):
        return None


def read_uncertainty(values):
    if values is None:
        return None
    if values["column"] is not None:
        return Uncertainty.from_column(int(values["column"]))
    return Uncertainty.constant(float(values["value"]))
