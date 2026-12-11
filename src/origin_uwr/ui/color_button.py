from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QPushButton

from .theme import BORDER


class ColorButton(QPushButton):
    color_changed = Signal(str)

    def __init__(self, color, title, parent=None):
        super().__init__(parent)
        self.title = title
        self.setMinimumWidth(110)
        self.set_color(color)
        self.clicked.connect(self.choose_color)


    def color(self):
        return self.current_color


    def set_color(self, color):
        self.current_color = QColor(color).name().upper()
        text_color = "#000000" if QColor(color).lightnessF() > 0.55 else "#FFFFFF"
        self.setText(self.current_color)
        self.setStyleSheet(
            f"QPushButton {{"
            f" background: {self.current_color};"
            f" color: {text_color};"
            f" border: 1px solid {BORDER};"
            f" border-radius: 5px;"
            f" padding: 4px 8px;"
            f" font-weight: normal;"
            f" }}"
        )


    def choose_color(self):
        chosen = QColorDialog.getColor(QColor(self.current_color), self, self.title)
        if chosen.isValid():
            self.set_color(chosen.name())
            self.color_changed.emit(self.current_color)
