from pathlib import Path

from matplotlib.backends.backend_qtagg import NavigationToolbar2QT
from PySide6.QtWidgets import QFileDialog, QMessageBox

IMAGE_FILTERS = {
    "PNG image (*.png)": ".png",
    "PDF document (*.pdf)": ".pdf",
    "SVG image (*.svg)": ".svg",
}


class PlotToolbar(NavigationToolbar2QT):
    def __init__(self, canvas, parent, theme_library):
        super().__init__(canvas, parent)
        self.theme_library = theme_library


    def save_figure(self, *args):
        theme = self.ask_theme()
        if theme is None:
            return

        path, selected_filter = QFileDialog.getSaveFileName(
            self, "Save plot", "plot.png", ";;".join(IMAGE_FILTERS)
        )
        if not path:
            return
        if not Path(path).suffix:
            path += IMAGE_FILTERS.get(selected_filter, ".png")

        try:
            self.canvas.export(path, theme)
        except (OSError, ValueError) as error:
            QMessageBox.warning(self, "Save plot", f"Could not save plot:\n{error}")


    def ask_theme(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Save plot")
        dialog.setText("Which theme should the saved plot use?")

        buttons = {
            dialog.addButton(name, QMessageBox.ButtonRole.AcceptRole): theme
            for name, theme in self.theme_library.themes().items()
        }
        dialog.addButton(QMessageBox.StandardButton.Cancel)

        current = self.canvas.plot_theme.name
        for button, theme in buttons.items():
            if theme.name == current:
                dialog.setDefaultButton(button)

        dialog.exec()
        return buttons.get(dialog.clickedButton())
