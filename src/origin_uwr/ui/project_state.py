import json
from dataclasses import asdict

from ..core import (
    PLOT_STYLES,
    FitSettings,
    PlotSettings,
    PlotState,
    Series,
    Uncertainty,
    find_model,
    read_range,
)
from .plot_themes import APP_THEME, BUILT_IN_THEMES, CUSTOM_THEME_NAME, theme_from_json


def save_plot(panel, title, sheet=0):
    canvas = panel.canvas
    return PlotState(
        title=title,
        theme=asdict(canvas.plot_theme),
        settings=None if panel.settings is None else asdict(panel.settings),
        body=canvas.body,
        generated_body=canvas.generated_body,
        names=list(canvas.columns),
        plotted_names=sorted(canvas.plotted_names),
        fits=panel.fits,
        sheet=sheet,
    )


def restore_plot(panel, state):
    panel.settings = read_settings(state.settings)
    fitted = panel.settings.fitted if panel.settings is not None else []
    panel.fits = {index: fit for index, fit in state.fits.items() if index in fitted}
    panel.select_fitted_series()
    panel.canvas.restore(state, read_theme(state.theme))


def read_theme(values):
    theme = BUILT_IN_THEMES.get(values.get("name"))
    if theme is not None:
        return theme
    return theme_from_json(json.dumps(values), APP_THEME).renamed(CUSTOM_THEME_NAME)


def read_settings(values):
    if values is None:
        return None
    try:
        if "series" not in values:
            return PlotSettings((read_series(values),))
        series = tuple(read_series(item) for item in values["series"])
        if not series:
            return None
        return PlotSettings(series, residuals=bool(values["residuals"]))
    except (KeyError, TypeError, ValueError):
        return None


def read_series(values):
    if values["style"] not in PLOT_STYLES:
        raise ValueError(f"Unknown style {values['style']}")
    return Series(
        x_column=int(values["x_column"]),
        y_column=int(values["y_column"]),
        x_error=read_uncertainty(values["x_error"]),
        y_error=read_uncertainty(values["y_error"]),
        style=values["style"],
        fit=read_fit(values.get("fit")),
    )


def read_fit(values):
    if values is None:
        return None
    return FitSettings(
        find_model(values["model"]).name, read_range(values["x_range"])
    )


def read_uncertainty(values):
    if values is None:
        return None
    if values["column"] is not None:
        return Uncertainty.from_column(int(values["column"]))
    return Uncertainty.constant(float(values["value"]))
