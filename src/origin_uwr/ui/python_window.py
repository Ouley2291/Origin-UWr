import hashlib
from pathlib import Path

from PySide6.QtCore import Qt, Signal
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

from ..core import (
    PlotCodeError,
    project_code,
    remove_project_lines,
    replace_plot_call,
)
from .code_editor import CodeEditor
from .script_session import ScriptSession
from .theme import ERROR, MUTED_TEXT

SCRIPTS_KEY = "python/scripts"
SCRIPT_FILTER = "Python script (*.py);;All files (*)"
HINT = (
    "The data of this sheet is at the top and follows the table. "
    "Write your code below it and click Run.\n"
    "plot(A, [B, C])   fit(A, B, 'a * x + b')   formula('C', 'A * B')\n"
    "propagate(C, 'D', A=0.1, B=0.2)   rename(C, 'P [W]')   sheet('Sheet2')['A']\n"
    "Ready to use: np, math, scipy, statistics, random. Others need import."
)
EXAMPLE = """\
for i in range(10):
    A[i] = i
    B[i] = 2 * i + 1

plot(A, B, style='Line', title='My plot')
print(B.mean())
"""
NO_OUTPUT = "Done. Nothing was printed or changed, use print(...) to show a value."


class PythonWindow(QDialog):
    script_changed = Signal()

    def __init__(self, main_window):
        super().__init__(main_window)
        self.main_window = main_window
        self.project_text = ""
        self.names = []
        self.last_script = ""
        self.is_running = False
        self.is_loading = False
        self.is_outdated = False
        self.setWindowTitle("Python")
        self.resize(680, 700)

        self.create_widgets()
        self.create_layout()
        self.connect_signals()


    @property
    def table(self):
        return self.main_window.table


    @property
    def settings(self):
        return self.main_window.theme_library.settings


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
        self.splitter.setSizes([400, 180])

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
        self.editor.textChanged.connect(self.on_text_changed)
        for shortcut in self.run_shortcuts:
            shortcut.activated.connect(self.run_code)


    def on_table_changed(self):
        if self.is_running:
            return
        self.is_outdated = True
        if self.isVisible():
            self.load_project_data()


    def showEvent(self, event):
        if self.is_outdated:
            self.load_project_data()
        super().showEvent(event)


    def load_project_data(self):
        body = self.body()
        if body is None:
            self.show_status(
                "The table changed, but this code has errors, "
                "so the data at the top is out of date.",
                ERROR,
            )
            return
        self.show_code(body)


    def show_code(self, body):
        columns = self.table.filled_columns()
        self.names = list(columns)
        self.project_text = project_code(columns, self.table.formulas)
        self.editor.update_code(self.project_text + body)
        self.is_outdated = False


    def body(self):
        text = self.editor.toPlainText()
        if text.startswith(self.project_text):
            return text[len(self.project_text) :]
        try:
            return remove_project_lines(text, self.names, self.table.formulas)
        except PlotCodeError:
            return None


    @property
    def script(self):
        body = self.body()
        return self.editor.toPlainText() if body is None else body


    def load_script(self, body):
        self.is_loading = True
        self.project_text = ""
        self.editor.clear()
        self.output.clear()
        self.show_status("")
        self.show_code(body)
        self.last_script = self.script
        self.is_loading = False


    def replace_plot_call(self, title, call, append=True):
        code = self.editor.toPlainText()
        self.editor.update_code(replace_plot_call(code, title, call, append))


    def old_script(self, csv_path):
        name = str(Path(csv_path).resolve()).lower()
        key = hashlib.sha256(name.encode()).hexdigest()
        return str(self.settings.value(f"{SCRIPTS_KEY}/{key}", "") or "")


    def on_text_changed(self):
        if self.is_loading:
            return
        script = self.script
        if script != self.last_script:
            self.last_script = script
            self.script_changed.emit()


    def run_code(self):
        self.editor.clear_error()
        self.is_running = True
        try:
            session = ScriptSession(self.main_window)
            result = session.run(self.editor.toPlainText(), self.names)
        finally:
            self.is_running = False

        lines = [result.output.rstrip("\n"), *session.messages]
        if result.error is None:
            self.show_code(session.body)
            self.show_status("Done")
        else:
            lines = [result.output.rstrip("\n"), f"[error] {result.error}"]
            if result.error.line:
                self.editor.show_error(result.error.line)
            self.show_status(str(result.error), ERROR)
        self.output.setPlainText("\n".join(filter(None, lines)) or NO_OUTPUT)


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
