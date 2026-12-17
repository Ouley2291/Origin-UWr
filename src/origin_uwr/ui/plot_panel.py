from PySide6.QtWidgets import QVBoxLayout, QWidget

from ..core import align_columns, same_columns
from .plot_canvas import PlotCanvas
from .plot_code_dialog import PlotCodeDialog
from .plot_toolbar import PlotToolbar


class PlotPanel(QWidget):
    def __init__(self, theme_library, column_source=None, parent=None):
        super().__init__(parent)

        self.settings = None
        self.fit_result = None
        self.fit_columns = None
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
        if self.fit_result is None:
            return False
        current = self.canvas.columns
        names = [name for name in self.fit_columns if name in current]
        return not same_columns(
            align_columns({name: self.fit_columns[name] for name in names}),
            align_columns({name: current[name] for name in names}),
        )


    @property
    def plot_theme(self):
        return self.canvas.plot_theme


    def show_plot(self, data, settings):
        self.settings = settings
        self.fit_result = None
        self.canvas.plot(data, settings.style)


    def show_fit(self, data, result, settings):
        self.settings = settings
        self.fit_result = result
        self.fit_columns = data.columns
        self.canvas.plot(data, settings.style, result)


    def open_code(self, title):
        if self.code_dialog is None:
            self.code_dialog = PlotCodeDialog(self.canvas, self)
        self.show_title(title)
        self.code_dialog.show()
        self.code_dialog.raise_()
        self.code_dialog.activateWindow()


    def show_title(self, title):
        if self.code_dialog is not None:
            self.code_dialog.setWindowTitle(f"{title} - code")


    def shows(self, settings, model_name):
        shown_model = self.fit_result.model.name if self.fit_result else None
        return (
            self.settings == settings
            and shown_model == model_name
            and not self.is_fit_outdated
        )


    def set_plot_theme(self, theme):
        self.canvas.set_plot_theme(theme)
