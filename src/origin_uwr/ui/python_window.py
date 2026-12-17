from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QVBoxLayout,
)

from .code_editor import CodeEditor
from .script_session import ScriptSession
from .theme import ERROR, MUTED_TEXT

SCRIPT_KEY = "python/script"
SCRIPT_FILTER = "Python script (*.py);;All files (*)"
HINT = (
    "Columns are arrays: A, B, C… Changes are saved to the table after Run.\n"
    "plot(A, B)   fit(A, B, 'Linear')   formula('C', 'A * B')   print()\n"
    "Ready to use: np, math, scipy, statistics, random. Others need import."
)
EXAMPLE = """\
C = A * B
A[0] = 5
plot(A, C, style='Line', title='Power')
result = fit(A, B, 'Linear')
print(result.summary())
"""


class PythonWindow(QDialog):
    def __init__(self, main_window, settings):
        super().__init__(main_window)
        self.main_window = main_window
        self.settings = settings
        self.setWindowTitle("Python")
        self.resize(680, 640)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()
        self.editor.set_code(str(settings.value(SCRIPT_KEY, "")))


    def create_widgets(self):
        self.hint_label = QLabel(HINT)
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet(f"color: {MUTED_TEXT};")

        self.editor = CodeEditor()
        self.editor.setPlaceholderText(EXAMPLE)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setPlaceholderText("Output will appear here")
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        self.open_button = self.create_button("Open…", "Open a Python script")
        self.save_button = self.create_button("Save as .py…", "Save this script")
        self.run_button = self.create_button("Run", "Ctrl+Enter")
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
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.addWidget(self.editor)
        self.splitter.addWidget(self.output)
        self.splitter.setSizes([400, 160])

        buttons = QHBoxLayout()
        buttons.addWidget(self.open_button)
        buttons.addWidget(self.save_button)
        buttons.addStretch()
        buttons.addWidget(self.run_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.hint_label)
        layout.addWidget(self.splitter, stretch=1)
        layout.addWidget(self.status_label)
        layout.addLayout(buttons)


    def connect_signals(self):
        self.run_button.clicked.connect(self.run_code)
        self.open_button.clicked.connect(self.open_script)
        self.save_button.clicked.connect(self.save_script)
        for shortcut in self.run_shortcuts:
            shortcut.activated.connect(self.run_code)


    def run_code(self):
        self.remember_script()
        self.editor.clear_error()
        result = ScriptSession(self.main_window).run(self.editor.toPlainText())
        self.output.setPlainText(result.output)

        if result.error is None:
            self.show_status("Done")
            return
        if result.error.line:
            self.editor.show_error(result.error.line)
        self.show_status(str(result.error), ERROR)


    def remember_script(self):
        self.settings.setValue(SCRIPT_KEY, self.editor.toPlainText())


    def hideEvent(self, event):
        self.remember_script()
        super().hideEvent(event)


    def open_script(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open script", "", SCRIPT_FILTER)
        if not path:
            return
        try:
            code = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            QMessageBox.warning(self, "Open script", f"Could not open file:\n{error}")
            return
        self.editor.set_code(code)
        self.show_status(f"Opened {path}")


    def save_script(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save script", "script.py", SCRIPT_FILTER
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".py"
        try:
            Path(path).write_text(self.editor.toPlainText(), encoding="utf-8")
        except OSError as error:
            QMessageBox.warning(self, "Save script", f"Could not save file:\n{error}")
            return
        self.show_status(f"Saved {path}")


    def show_status(self, text, color=MUTED_TEXT):
        self.status_label.setStyleSheet(f"color: {color};")
        self.status_label.setText(text)
