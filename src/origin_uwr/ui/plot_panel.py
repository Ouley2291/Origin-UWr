from PySide6.QtWidgets import QVBoxLayout, QWidget

from .plot_canvas import PlotCanvas
from .plot_code_dialog import PlotCodeDialog
from .plot_toolbar import PlotToolbar


class PlotPanel(QWidget):
    def __init__(self, theme_library, parent=None):
        super().__init__(parent)

        self.settings = None
        self.fit_result = None
        self.code_dialog = None
        self.canvas = PlotCanvas(self)
        self.toolbar = PlotToolbar(self.canvas, self, theme_library)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.canvas, stretch=1)


    @property
    def is_empty(self):
        return self.canvas.data is None and not self.has_custom_code


    @property
    def has_custom_code(self):
        if self.code_dialog is not None and self.code_dialog.has_pending_changes:
            return True
        return self.canvas.has_custom_code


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
        self.canvas.plot(data, settings.style, result)


    def open_code(self, title):
        if self.code_dialog is None:
            self.code_dialog = PlotCodeDialog(self.canvas, self)
        self.code_dialog.setWindowTitle(f"{title} - code")
        self.code_dialog.show()
        self.code_dialog.raise_()
        self.code_dialog.activateWindow()


    def set_plot_theme(self, theme):
        self.canvas.set_plot_theme(theme)
