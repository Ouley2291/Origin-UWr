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

from ..core import PlotCodeError, remove_column_lines
from .code_editor import CodeEditor
from .theme import ERROR, MUTED_TEXT

LINKED_HINT = (
    "Each table column is a variable: A, B, C…\n"
    "Change the arrays and click Run to update the table. "
    "Add a line like C = A * B to calculate a new column.\n"
    "Also available: fig, ax, theme, np, math, scipy"
)
UNLINKED_HINT = (
    "This plot uses data from a previous table, "
    "so changes here do not affect the current one.\n"
    "Also available: fig, ax, theme, np, math, scipy"
)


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
        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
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
        self.canvas.columns_changed.connect(self.load_columns)


    @property
    def has_pending_changes(self):
        return self.editor.toPlainText() != self.canvas.code


    def load_code(self):
        self.editor.set_code(self.canvas.code)
        self.columns_text = self.canvas.columns_text
        self.update_hint()
        self.show_status("")


    def load_columns(self):
        text = self.editor.toPlainText()
        new_columns_text = self.canvas.columns_text

        if text.startswith(self.columns_text):
            body = text[len(self.columns_text) :]
        else:
            try:
                body = remove_column_lines(text, self.canvas.columns)
            except PlotCodeError:
                self.show_status(
                    "The table changed, but this code has errors, "
                    "so its arrays are out of date. Reset loads the current data.",
                    ERROR,
                )
                return

        self.editor.update_code(new_columns_text + body)
        self.columns_text = new_columns_text


    def update_hint(self):
        linked = self.canvas.is_linked
        self.hint_label.setText(LINKED_HINT if linked else UNLINKED_HINT)


    def run_code(self):
        try:
            saved, local = self.canvas.apply_code(self.editor.toPlainText())
        except PlotCodeError as error:
            if error.line:
                self.editor.show_error(error.line)
            self.show_status(str(error), ERROR)
            return
        self.editor.update_code(self.canvas.code)
        self.columns_text = self.canvas.columns_text
        self.editor.clear_error()
        self.show_status(self.run_summary(saved, local))


    @staticmethod
    def run_summary(saved, local):
        lines = ["Plot updated"]
        if saved:
            lines.append(f"Saved to the table: {', '.join(saved)}")
        if local:
            lines.append(
                f"Only in this plot: {', '.join(local)} "
                "(a column formula can use only columns, numbers and libraries)"
            )
        return "\n".join(lines)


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
