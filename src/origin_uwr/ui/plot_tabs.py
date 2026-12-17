from PySide6.QtCore import Signal
from PySide6.QtWidgets import QInputDialog, QLineEdit, QTabWidget

from .plot_panel import PlotPanel
from .plot_themes import CUSTOM_THEME_NAME


class PlotTabs(QTabWidget):
    plot_selected = Signal(object)
    columns_changed = Signal()
    columns_edited = Signal(object, object)

    def __init__(self, theme_library, column_source=None, parent=None):
        super().__init__(parent)
        self.theme_library = theme_library
        self.column_source = column_source

        self.setDocumentMode(True)
        self.setMovable(True)
        self.setTabsClosable(True)
        self.setUsesScrollButtons(True)

        self.connect_signals()
        self.add_plot()


    def connect_signals(self):
        self.currentChanged.connect(self.on_current_changed)
        self.tabCloseRequested.connect(self.close_plot)
        self.tabBarDoubleClicked.connect(self.rename_plot)
        self.theme_library.custom_theme_changed.connect(self.update_custom_theme)


    def panels(self):
        return [self.widget(i) for i in range(self.count())]


    def current_panel(self):
        return self.currentWidget()


    def add_plot(self):
        panel = PlotPanel(self.theme_library, self.column_source)
        panel.canvas.columns_changed.connect(self.columns_changed)
        panel.canvas.columns_edited.connect(self.columns_edited)
        current = self.current_panel()
        if current is not None:
            panel.set_plot_theme(current.plot_theme)

        index = self.addTab(panel, self.next_title())
        self.setTabToolTip(index, "Double-click to rename")
        self.setCurrentIndex(index)


    def select_or_add(self, title):
        for index in range(self.count()):
            if self.tabText(index) == title:
                self.setCurrentIndex(index)
                return
        if not self.current_panel().is_empty:
            self.add_plot()
        self.setTabText(self.currentIndex(), title)


    def next_title(self):
        used = {self.tabText(i) for i in range(self.count())}
        number = 1
        while f"Plot {number}" in used:
            number += 1
        return f"Plot {number}"


    def close_plot(self, index):
        panel = self.widget(index)
        self.removeTab(index)
        if self.count() == 0:
            self.add_plot()
            self.current_panel().set_plot_theme(panel.plot_theme)
            self.plot_selected.emit(self.current_panel())
        panel.deleteLater()


    def rename_plot(self, index):
        if index < 0:
            return
        title, accepted = QInputDialog.getText(
            self,
            "Rename plot",
            "Plot name:",
            QLineEdit.EchoMode.Normal,
            self.tabText(index),
        )
        if accepted and title.strip():
            self.setTabText(index, title.strip())


    def open_code(self):
        self.current_panel().open_code(self.tabText(self.currentIndex()))


    def start_new_data(self):
        for panel in self.panels():
            if not panel.is_empty:
                panel.unlink()
        if not self.current_panel().is_empty:
            self.add_plot()


    def refresh_columns(self):
        for panel in self.panels():
            panel.canvas.refresh_columns()


    def set_plot_theme(self, theme):
        self.current_panel().set_plot_theme(theme)


    def update_custom_theme(self, theme):
        for panel in self.panels():
            if panel.plot_theme.name == CUSTOM_THEME_NAME:
                panel.set_plot_theme(theme)


    def on_current_changed(self, index):
        if index >= 0:
            self.plot_selected.emit(self.widget(index))
