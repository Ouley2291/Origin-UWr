import builtins
import keyword
import os
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QColor,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit

from .theme import ERROR_LINE

INDENT = "    "

TOKEN_COLORS = {
    "comment": "#7F9A9A",
    "string": "#ECC48D",
    "number": "#F78C6C",
    "keyword": "#C792EA",
    "builtin": "#82AAFF",
}

TOKEN_PATTERN = re.compile(
    r"(?P<comment>#.*)"
    r"|(?P<string>\"(?:\\.|[^\"\\])*\"?|'(?:\\.|[^'\\])*'?)"
    r"|(?P<number>\b\d+(?:\.\d*)?(?:[eE][+-]?\d+)?\b)"
    r"|(?P<word>\b[^\W\d]\w*\b)"
)


def qt_length(text):
    return len(text.encode("utf-16-le")) // 2


class PythonHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self.formats = {
            name: self.create_format(color) for name, color in TOKEN_COLORS.items()
        }


    @staticmethod
    def create_format(color):
        text_format = QTextCharFormat()
        text_format.setForeground(QColor(color))
        return text_format


    def highlightBlock(self, text):
        for match in TOKEN_PATTERN.finditer(text):
            kind = self.token_kind(match)
            if kind in self.formats:
                length = match.end() - match.start()
                self.setFormat(match.start(), length, self.formats[kind])


    @staticmethod
    def token_kind(match):
        if match.lastgroup != "word":
            return match.lastgroup
        if keyword.iskeyword(match.group()):
            return "keyword"
        if hasattr(builtins, match.group()):
            return "builtin"
        return None


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.highlighter = PythonHighlighter(self.document())
        self.textChanged.connect(self.clear_error)


    def set_code(self, code):
        self.update_code(code)
        self.moveCursor(QTextCursor.MoveOperation.Start)


    def update_code(self, code):
        old = self.toPlainText()
        if code == old:
            return
        start = len(os.path.commonprefix([old, code]))
        old_rest = old[start:]
        new_rest = code[start:]
        same_end = len(os.path.commonprefix([old_rest[::-1], new_rest[::-1]]))
        removed = old_rest[: len(old_rest) - same_end]
        inserted = new_rest[: len(new_rest) - same_end]

        position = qt_length(old[:start])
        cursor = QTextCursor(self.document())
        cursor.setPosition(position)
        cursor.setPosition(
            position + qt_length(removed), QTextCursor.MoveMode.KeepAnchor
        )
        cursor.insertText(inserted)


    def keyPressEvent(self, event):
        plain = event.modifiers() == Qt.KeyboardModifier.NoModifier
        if plain and event.key() == Qt.Key.Key_Tab:
            self.insertPlainText(INDENT)
        elif plain and event.key() == Qt.Key.Key_Return:
            self.insert_new_line()
        else:
            super().keyPressEvent(event)


    def insert_new_line(self):
        cursor = self.textCursor()
        before = cursor.block().text()[: cursor.positionInBlock()]
        indent = before[: len(before) - len(before.lstrip())]
        if before.rstrip().endswith((":", "(", "[", "{")):
            indent += INDENT
        cursor.insertText("\n" + indent)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()


    def show_error(self, line):
        block = self.document().findBlockByNumber(line - 1)
        if not block.isValid():
            return
        cursor = QTextCursor(block)
        self.setTextCursor(cursor)

        selection = QTextEdit.ExtraSelection()
        selection.cursor = cursor
        selection.format.setBackground(QColor(ERROR_LINE))
        selection.format.setProperty(
            QTextCharFormat.Property.FullWidthSelection, True
        )
        self.setExtraSelections([selection])


    def clear_error(self):
        self.setExtraSelections([])
