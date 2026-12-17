from dataclasses import dataclass, replace

from .uncertainty import Uncertainty

PLOT_STYLES = {
    "Line": {"linestyle": "-", "marker": ""},
    "Scatter": {"linestyle": "", "marker": "o"},
    "Line + markers": {"linestyle": "-", "marker": "o"},
}
SERIES_MARKERS = ["o", "s", "^", "D", "v", "P"]


@dataclass(frozen=True)
class FitSettings:
    model: str
    x_range: tuple[float | None, float | None] | None = None


@dataclass(frozen=True)
class Series:
    x_column: int
    y_column: int
    x_error: Uncertainty | None = None
    y_error: Uncertainty | None = None
    style: str = "Scatter"
    fit: FitSettings | None = None


    @property
    def columns(self):
        return self.x_column, self.y_column


    @property
    def has_uncertainties(self):
        return self.x_error is not None or self.y_error is not None


    def style_options(self, number=0):
        options = dict(PLOT_STYLES[self.style])
        if options["marker"]:
            options["marker"] = SERIES_MARKERS[number % len(SERIES_MARKERS)]
        return options


@dataclass(frozen=True)
class PlotSettings:
    series: tuple[Series, ...]
    residuals: bool = False


    @property
    def fitted(self):
        return [index for index, item in enumerate(self.series) if item.fit is not None]


    def find(self, columns):
        for index, series in enumerate(self.series):
            if series.columns == columns:
                return index
        return None


    def with_series(self, series):
        index = self.find(series.columns)
        if index is None:
            return replace(self, series=(*self.series, series))
        before, after = self.series[:index], self.series[index + 1 :]
        return replace(self, series=(*before, series, *after))
