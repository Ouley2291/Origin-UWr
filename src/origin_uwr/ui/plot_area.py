from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QSizePolicy, QToolButton, QWidget

from .icons import load_icon
from .plot_tabs import PlotTabs

MINIMIZED_WIDTH = 32
UNLIMITED_WIDTH = 16777215


class PlotArea(QWidget):
    minimized_changed = Signal(bool)

    def __init__(self, theme_library, column_source=None, parent=None):
        super().__init__(parent)
        self.is_minimized = False
        self.full_width = 0

        self.create_widgets(theme_library, column_source)
        self.create_layout()
        self.connect_signals()


    def create_widgets(self, theme_library, column_source):
        self.tabs = PlotTabs(theme_library, column_source)
        self.add_button = self.create_button("", "New plot")
        self.add_button.setIcon(load_icon("plus"))
        self.code_button = self.create_button("", "Edit plot code")
        self.code_button.setIcon(load_icon("code"))
        self.minimize_button = self.create_button("–", "Minimize plots")

        self.restore_button = self.create_button("«", "Show plots")
        self.restore_button.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.restore_button.hide()


    @staticmethod
    def create_button(text, tooltip):
        button = QToolButton()
        button.setObjectName("plotAreaButton")
        button.setText(text)
        button.setToolTip(tooltip)
        return button


    def create_layout(self):
        corner = QWidget()
        corner_layout = QHBoxLayout(corner)
        corner_layout.setContentsMargins(4, 2, 4, 2)
        corner_layout.setSpacing(4)
        corner_layout.addWidget(self.add_button)
        corner_layout.addWidget(self.code_button)
        corner_layout.addWidget(self.minimize_button)
        self.tabs.setCornerWidget(corner)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.tabs)
        layout.addWidget(self.restore_button)


    def connect_signals(self):
        self.add_button.clicked.connect(self.tabs.add_plot)
        self.code_button.clicked.connect(self.tabs.open_code)
        self.minimize_button.clicked.connect(self.minimize)
        self.restore_button.clicked.connect(self.restore)


    def minimize(self):
        self.set_minimized(True)


    def restore(self):
        self.set_minimized(False)


    def set_minimized(self, minimized):
        if minimized == self.is_minimized:
            return
        self.is_minimized = minimized
        if minimized:
            self.full_width = self.width()
        self.tabs.setVisible(not minimized)
        self.restore_button.setVisible(minimized)
        self.setMaximumWidth(MINIMIZED_WIDTH if minimized else UNLIMITED_WIDTH)
        self.minimized_changed.emit(minimized)
