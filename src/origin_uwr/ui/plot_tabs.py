import re

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import QInputDialog, QLineEdit, QTabWidget

from .plot_panel import PlotPanel
from .plot_themes import CUSTOM_THEME_NAME
from .project_state import restore_plot, save_plot

AUTOMATIC_TITLE = re.compile(r"Plot \d+|[A-Z]{1,2} vs [A-Z]{1,2}( \(\d+\))?")


class PlotTabs(QTabWidget):
    plot_selected = Signal(object)
    columns_changed = Signal()
    columns_edited = Signal(object, object)
    plots_changed = Signal()
    plot_closed = Signal(str)
    plot_renamed = Signal(object, str, str)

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
        self.tabBar().tabMoved.connect(self.plots_changed)
        self.tabBarDoubleClicked.connect(self.rename_plot)
        self.theme_library.custom_theme_changed.connect(self.update_custom_theme)


    def panels(self):
        return [self.widget(i) for i in range(self.count())]


    def current_panel(self):
        return self.currentWidget()


    def add_plot(self):
        current = self.current_panel()
        panel = self.add_panel(self.next_title())
        if current is not None:
            panel.set_plot_theme(current.plot_theme)
        self.setCurrentWidget(panel)
        self.plots_changed.emit()


    def add_panel(self, title):
        panel = PlotPanel(self.theme_library, self.column_source)
        panel.canvas.columns_changed.connect(self.columns_changed)
        panel.canvas.columns_edited.connect(self.columns_edited)
        panel.canvas.code_changed.connect(self.plots_changed)
        panel.canvas.plot_replaced.connect(self.plots_changed)
        index = self.addTab(panel, title)
        self.setTabToolTip(index, "Double-click to rename")
        return panel


    def select_or_add(self, title):
        panel = self.find_panel(title)
        if panel is not None:
            self.setCurrentWidget(panel)
            return
        if not self.current_panel().is_empty:
            self.add_plot()
        self.set_title(self.currentIndex(), title)


    def find_panel(self, title):
        for index, panel in enumerate(self.panels()):
            if self.tabText(index) == title:
                return panel
        return None


    def current_title(self):
        return self.tabText(self.currentIndex())


    def name_current_plot(self, title):
        current = self.current_title()
        if not AUTOMATIC_TITLE.fullmatch(current):
            return
        others = {self.tabText(i) for i in range(self.count())} - {current}
        unique = title
        number = 2
        while unique in others:
            unique = f"{title} ({number})"
            number += 1
        self.set_title(self.currentIndex(), unique)


    def set_title(self, index, title):
        self.setTabText(index, title)
        self.widget(index).show_title(title)
        self.plots_changed.emit()


    def next_title(self):
        used = {self.tabText(i) for i in range(self.count())}
        number = 1
        while f"Plot {number}" in used:
            number += 1
        return f"Plot {number}"


    def close_plot(self, index):
        panel = self.widget(index)
        title = self.tabText(index)
        self.removeTab(index)
        if self.count() == 0:
            self.add_plot()
            self.current_panel().set_plot_theme(panel.plot_theme)
            self.plot_selected.emit(self.current_panel())
        panel.deleteLater()
        self.plots_changed.emit()
        self.plot_closed.emit(title)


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
            old_title = self.tabText(index)
            self.set_title(index, title.strip())
            self.plot_renamed.emit(self.widget(index), old_title, title.strip())


    def open_code(self):
        self.current_panel().open_code(self.current_title())


    def save_state(self):
        return [save_plot(panel, self.tabText(i)) for i, panel in enumerate(self.panels())]


    def restore_state(self, states, current=0):
        old_panels = self.panels()
        with QSignalBlocker(self):
            self.clear()
            for state in states:
                restore_plot(self.add_panel(state.title), state)
            if not states:
                self.add_panel(self.next_title())
            self.setCurrentIndex(current)
        for panel in old_panels:
            panel.deleteLater()
        self.plot_selected.emit(self.current_panel())


    def refresh_columns(self):
        for panel in self.panels():
            panel.canvas.refresh_columns()


    def set_plot_theme(self, theme):
        self.current_panel().set_plot_theme(theme)
        self.plots_changed.emit()


    def update_custom_theme(self, theme):
        for panel in self.panels():
            if panel.plot_theme.name == CUSTOM_THEME_NAME:
                panel.set_plot_theme(theme)


    def on_current_changed(self, index):
        if index >= 0:
            self.plot_selected.emit(self.widget(index))
