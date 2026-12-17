from pathlib import Path

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..core import PlotCodeError
from .code_editor import CodeEditor
from .theme import ERROR, MUTED_TEXT

HINT = "Available: x, y, x_errors, y_errors, fig, ax, np, theme"


class PlotCodeDialog(QDialog):
    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.canvas = canvas
        self.resize(640, 680)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()
        self.load_code()


    def create_widgets(self):
        self.hint_label = QLabel(HINT)
        self.hint_label.setStyleSheet(f"color: {MUTED_TEXT};")
        self.editor = CodeEditor()
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        self.run_button = self.create_button("Run", "Ctrl+Enter")
        self.reset_button = self.create_button("Reset", "Bring back the original code")
        self.save_button = self.create_button(
            "Save as .py…", "Save a script that also works outside the app"
        )
        self.run_shortcuts = [
            QShortcut(QKeySequence(keys), self)
            for keys in ("Ctrl+Return", "Ctrl+Enter")
        ]


    @staticmethod
    def create_button(text, tooltip):
        button = QPushButton(text)
        button.setToolTip(tooltip)
        button.setAutoDefault(False)
        return button


    def create_layout(self):
        buttons = QHBoxLayout()
        buttons.addWidget(self.save_button)
        buttons.addStretch()
        buttons.addWidget(self.reset_button)
        buttons.addWidget(self.run_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.hint_label)
        layout.addWidget(self.editor, stretch=1)
        layout.addWidget(self.status_label)
        layout.addLayout(buttons)


    def connect_signals(self):
        self.run_button.clicked.connect(self.run_code)
        self.reset_button.clicked.connect(self.reset_code)
        self.save_button.clicked.connect(self.save_script)
        for shortcut in self.run_shortcuts:
            shortcut.activated.connect(self.run_code)
        self.canvas.plot_replaced.connect(self.load_code)


    @property
    def has_pending_changes(self):
        return self.editor.toPlainText() != self.canvas.code


    def load_code(self):
        self.editor.set_code(self.canvas.code)
        self.show_status("")


    def run_code(self):
        try:
            self.canvas.apply_code(self.editor.toPlainText())
        except PlotCodeError as error:
            if error.line:
                self.editor.show_error(error.line)
            self.show_status(str(error), ERROR)
            return
        self.editor.clear_error()
        self.show_status("Plot updated")


    def reset_code(self):
        self.editor.set_code(self.canvas.generated_code)
        self.run_code()


    def save_script(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save script", "plot.py", "Python script (*.py)"
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".py"

        script = self.canvas.script(self.editor.toPlainText())
        try:
            Path(path).write_text(script, encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(self, "Save script", f"Could not save file:\n{error}")
            return
        self.show_status(f"Saved {path}")


    def show_status(self, text, color=MUTED_TEXT):
        self.status_label.setStyleSheet(f"color: {color};")
        self.status_label.setText(text)
