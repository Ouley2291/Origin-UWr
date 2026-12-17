from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..core import PlotFit, align_columns, renamed_lines, same_columns, series_labels
from .plot_canvas import PlotCanvas
from .plot_code_dialog import PlotCodeDialog
from .plot_toolbar import PlotToolbar


class PlotPanel(QWidget):
    def __init__(self, theme_library, column_source=None, parent=None):
        super().__init__(parent)

        self.settings = None
        self.fits = {}
        self.active_series = 0
        self.code_dialog = None
        self.canvas = PlotCanvas(self, column_source)
        self.toolbar = PlotToolbar(self.canvas, self, theme_library)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, stretch=1)


    @property
    def is_empty(self):
        return not self.canvas.has_plot and not self.has_custom_code


    @property
    def has_custom_code(self):
        if self.code_dialog is not None and self.code_dialog.has_pending_changes:
            return True
        return self.canvas.has_custom_code


    @property
    def is_fit_outdated(self):
        return any(self.has_changed(fit.columns) for fit in self.fits.values())


    def has_changed(self, columns):
        current = self.canvas.columns
        names = [name for name in columns if name in current]
        return not same_columns(
            align_columns({name: columns[name] for name in names}),
            align_columns({name: current[name] for name in names}),
        )


    @property
    def results(self):
        return {index: fit.result for index, fit in self.fits.items()}


    @property
    def plot_theme(self):
        return self.canvas.plot_theme


    def select_fitted_series(self):
        fitted = self.settings.fitted if self.settings is not None else []
        self.active_series = fitted[0] if fitted else 0


    def fit_summary(self, names):
        results = self.results
        if self.settings is None or len(self.settings.series) == 1:
            return "\n\n".join(result.summary() for result in results.values())
        labels = series_labels(self.label_pairs(names))
        return "\n\n".join(
            f"[{labels[index]}]\n{result.summary()}"
            for index, result in results.items()
        )


    def show_plot(self, plots, settings, results):
        self.settings = settings
        self.select_fitted_series()
        self.fits = {
            index: PlotFit(result, plots[index].columns)
            for index, result in results.items()
        }
        others = [
            (data, series.style_options(number))
            for number, (data, series) in enumerate(
                zip(plots, settings.series, strict=True)
            )
        ]
        self.canvas.plot(
            plots[0],
            settings.series[0].style,
            results,
            others[1:],
            settings.residuals,
        )


    def open_code(self, title):
        if self.code_dialog is None:
            self.code_dialog = PlotCodeDialog(self.canvas, self)
        self.show_title(title)
        self.code_dialog.show()
        self.code_dialog.raise_()
        self.code_dialog.activateWindow()


    def rename_column(self, column, old_name, names):
        if self.settings is None:
            return
        if not any(column in series.columns for series in self.settings.series):
            return
        old_names = [*names[:column], old_name, *names[column + 1 :]]
        models = [
            None if series.fit is None else series.fit.model
            for series in self.settings.series
        ]
        self.canvas.rename_labels(
            renamed_lines(self.label_pairs(old_names), self.label_pairs(names), models)
        )


    def label_pairs(self, names):
        return [
            (names[series.x_column], names[series.y_column])
            for series in self.settings.series
        ]


    def show_title(self, title):
        if self.code_dialog is not None:
            self.code_dialog.setWindowTitle(f"{title} - code")


    def shows(self, settings):
        return self.settings == settings and not self.is_fit_outdated


    def set_plot_theme(self, theme):
        self.canvas.set_plot_theme(theme)
