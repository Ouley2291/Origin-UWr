import math
import re

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QPen, QUndoStack
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QInputDialog,
    QLineEdit,
    QMessageBox,
    QStyle,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QTableWidgetSelectionRange,
)

from ..core import (
    Dataset,
    FormulaError,
    align_columns,
    calculate,
    calculate_all,
    calculation_order,
    column_index,
    column_letter,
    formula_inputs,
    from_clipboard_text,
    normalize_formula,
    number_text,
    parse_number,
    to_clipboard_text,
    with_inputs,
)
from .table_commands import CellChangeCommand
from .theme import ACCENT, RANGE_SELECTION

DEFAULT_ROWS = 100
DEFAULT_COLUMNS = 52
CURRENT_CELL_BORDER = 2
MAX_HEADER_FORMULA = 20
FORMULA_HELP = (
    "Use column letters and np, for example: A * B or np.sqrt(A)\n"
    "Leave it empty to remove the formula and keep the values."
)


class CellDelegate(QStyledItemDelegate):
    def __init__(self, table):
        super().__init__(table)
        self.table = table


    def paint(self, painter, option, index):
        is_current = index == self.table.currentIndex()
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)

        option.state &= ~QStyle.StateFlag.State_Selected
        option.state &= ~QStyle.StateFlag.State_HasFocus

        if is_selected and not is_current:
            painter.fillRect(option.rect, QColor(RANGE_SELECTION))

        super().paint(painter, option, index)

        if is_current:
            self.draw_border(painter, option.rect)


    def setModelData(self, editor, model, index):
        old = index.data() or ""
        new = editor.text()
        if new != old:
            self.table.apply_changes(
                [(index.row(), index.column(), old, new)], "Edit cell"
            )


    @staticmethod
    def draw_border(painter, rect):
        painter.save()
        painter.setPen(QPen(QColor(ACCENT), CURRENT_CELL_BORDER))
        half = CURRENT_CELL_BORDER // 2
        painter.drawRect(rect.adjusted(half, half, -half, -half))
        painter.restore()


class DataTable(QTableWidget):
    columns_changed = Signal()
    data_changed = Signal()

    def __init__(self, rows=DEFAULT_ROWS, columns=DEFAULT_COLUMNS, parent=None):
        super().__init__(parent)
        self.default_rows = rows
        self.default_columns = columns
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setItemDelegate(CellDelegate(self))
        self.undo_stack = QUndoStack(self)
        self.formulas = {}
        self.horizontalHeader().sectionDoubleClicked.connect(self.edit_formula)
        self.create_actions()
        self.reset_table()


    def create_actions(self):
        self.undo_action = self.undo_stack.createUndoAction(self, "&Undo")
        self.undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self.redo_action = self.undo_stack.createRedoAction(self, "&Redo")
        self.redo_action.setShortcut(QKeySequence("Ctrl+Y"))
        self.addAction(self.undo_action)
        self.addAction(self.redo_action)

        separator = QAction(self)
        separator.setSeparator(True)
        self.addAction(separator)

        self.cut_action = self.add_table_action(
            "Cu&t", QKeySequence.StandardKey.Cut, self.cut_selection
        )
        self.copy_action = self.add_table_action(
            "&Copy", QKeySequence.StandardKey.Copy, self.copy_selection
        )
        self.paste_action = self.add_table_action(
            "&Paste", QKeySequence.StandardKey.Paste, self.paste
        )
        self.delete_action = self.add_table_action(
            "&Delete", QKeySequence.StandardKey.Delete, self.delete_selection
        )
        self.formula_action = QAction("Column &formula…", self)
        self.formula_action.triggered.connect(self.edit_current_formula)
        self.addAction(self.formula_action)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.ActionsContextMenu)


    def add_table_action(self, text, shortcut, slot):
        action = QAction(text, self)
        action.setShortcut(shortcut)
        action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        action.triggered.connect(slot)
        self.addAction(action)
        return action


    def reset_table(self):
        self.show_dataset(Dataset())


    def show_dataset(self, dataset):
        self.undo_stack.clear()
        self.clear()
        self.formulas = {}
        self.setRowCount(max(self.default_rows, dataset.row_count))
        self.setColumnCount(max(self.default_columns, dataset.column_count))
        self.column_titles = [
            dataset.column_title(i) for i in range(dataset.column_count)
        ]
        self.update_headers()
        self.update_row_numbers()
        self.fill_cells(dataset.rows)
        self.fit_column_widths()


    def fit_column_widths(self):
        self.resizeColumnsToContents()
        minimum = self.horizontalHeader().defaultSectionSize()
        for column in range(self.columnCount()):
            if self.columnWidth(column) < minimum:
                self.setColumnWidth(column, minimum)


    def update_headers(self):
        labels = [self.header_label(i) for i in range(self.columnCount())]
        self.setHorizontalHeaderLabels(labels)
        for name, formula in self.formulas.items():
            item = self.horizontalHeaderItem(column_index(name))
            if item is not None:
                item.setToolTip(f"{name} = {formula}")


    def update_row_numbers(self):
        self.setVerticalHeaderLabels([str(row) for row in range(self.rowCount())])


    def header_label(self, index):
        title = self.column_title(index)
        letter = column_letter(index)
        formula = self.formulas.get(letter, "")
        if len(formula) > MAX_HEADER_FORMULA:
            formula = formula[:MAX_HEADER_FORMULA] + "…"
        lines = [letter, title, f"= {formula}" if formula else ""]
        return "\n".join(line for line in lines if line)


    def column_title(self, index):
        if index < len(self.column_titles):
            return self.column_titles[index]
        return ""


    def fill_cells(self, rows):
        for row_number, row in enumerate(rows):
            for column, value in enumerate(row):
                self.setItem(row_number, column, QTableWidgetItem(value))


    def column_names(self):
        return [
            self.column_title(i) or column_letter(i) for i in range(self.columnCount())
        ]


    def to_dataset(self, delimiter=","):
        rows = [
            [self.cell_text(row, column) for column in range(self.columnCount())]
            for row in range(self.rowCount())
        ]
        titles = [self.column_title(i) for i in range(self.columnCount())]
        return Dataset(header=titles, rows=rows, delimiter=delimiter)


    def cell_text(self, row, column):
        item = self.item(row, column)
        return item.text() if item else ""


    def column_texts(self, column):
        return [self.cell_text(row, column) for row in range(self.rowCount())]


    def numeric_columns(self, letters):
        columns = {}
        for name in with_inputs(letters, self.formulas):
            index = column_index(name)
            if index < self.columnCount():
                values = [parse_number(text) for text in self.column_texts(index)]
                columns[name] = np.array(values, dtype=float)
        return align_columns(columns)


    def write_columns(self, columns, new_formulas=None, text="Edit plot code"):
        new_formulas = new_formulas or {}
        formulas = {
            name: formula
            for name, formula in self.formulas.items()
            if name not in columns
        }
        formulas.update(new_formulas)

        changes = []
        for name, values in columns.items():
            changes += self.column_changes(column_index(name), values)

        calculated = self.preview_formulas(columns, new_formulas, formulas)
        for name, values in calculated.items():
            changes += self.column_changes(column_index(name), values, False)

        lengths = [len(values) for values in (columns | calculated).values()]
        rows = max([self.rowCount(), *lengths])
        self.apply_changes(changes, text, (rows, self.columnCount()), formulas)


    def preview_formulas(self, columns, new_formulas, formulas):
        names = with_inputs(new_formulas, formulas)
        needed = {name: formulas[name] for name in names if name in formulas}
        values = calculate_all(needed, {**self.numeric_columns(names), **columns})
        return {name: values[name] for name in new_formulas}


    def column_changes(self, column, values, keep_text=True):
        texts = self.column_texts(column)
        decimal_comma = any("," in text for text in texts)
        count = max(len(texts), len(values))

        changes = []
        for row in range(count):
            old = texts[row] if row < len(texts) else ""
            new = values[row] if row < len(values) else math.nan
            is_text = old != "" and math.isnan(parse_number(old))
            if not self.same_number(parse_number(old), new) or (
                is_text and not keep_text
            ):
                changes.append((row, column, old, number_text(new, decimal_comma)))
        return changes


    def set_formulas(self, formulas):
        if formulas == self.formulas:
            return
        self.formulas = dict(formulas)
        self.update_headers()


    def recalculate(self):
        for name in calculation_order(self.formulas):
            formula = self.formulas[name]
            try:
                values = calculate(
                    formula, self.numeric_columns(formula_inputs(formula))
                )
            except FormulaError:
                values = np.array([])
            self.show_calculated(column_index(name), values[: self.rowCount()])


    def show_calculated(self, column, values):
        for row, _, _, text in self.column_changes(column, values, False):
            self.set_cell_text(row, column, text)


    def edit_current_formula(self):
        if self.currentColumn() >= 0:
            self.edit_formula(self.currentColumn())


    def edit_formula(self, column):
        name = column_letter(column)
        text = self.formulas.get(name, "")
        while True:
            text, accepted = QInputDialog.getText(
                self,
                "Column formula",
                f"{FORMULA_HELP}\n\n{name} =",
                QLineEdit.EchoMode.Normal,
                text,
            )
            if not accepted:
                return
            try:
                self.set_formula(name, text)
                return
            except FormulaError as error:
                QMessageBox.warning(self, "Column formula", str(error))


    def set_formula(self, name, text):
        text = re.sub(rf"^\s*{name}\s*=(?!=)", "", text).strip()
        if not text:
            formulas = {k: v for k, v in self.formulas.items() if k != name}
            self.apply_changes([], "Remove formula", formulas=formulas)
            return

        formula = normalize_formula(text)
        if formula_inputs(formula):
            self.write_columns({}, {name: formula}, "Set formula")
        else:
            self.write_columns({name: calculate(formula, {})}, text="Fill column")


    @staticmethod
    def same_number(first, second):
        return first == second or (math.isnan(first) and math.isnan(second))


    def set_cell_text(self, row, column, text):
        item = self.item(row, column)
        if item is None:
            if not text:
                return
            self.setItem(row, column, QTableWidgetItem(text))
        else:
            item.setText(text)


    def write_cells(self, values):
        for row, column, text in values:
            self.set_cell_text(row, column, text)
        self.recalculate()
        self.select_cells([(row, column) for row, column, _ in values])
        self.data_changed.emit()


    def select_cells(self, cells):
        if not cells:
            return
        top = min(row for row, _ in cells)
        left = min(column for _, column in cells)
        bottom = max(row for row, _ in cells)
        right = max(column for _, column in cells)
        self.clearSelection()
        self.setCurrentCell(top, left)
        self.setRangeSelected(QTableWidgetSelectionRange(top, left, bottom, right), True)


    def resize_grid(self, rows, columns):
        self.setRowCount(rows)
        self.update_row_numbers()
        if columns != self.columnCount():
            self.setColumnCount(columns)
            self.update_headers()
            self.fit_column_widths()
            self.columns_changed.emit()


    def apply_changes(self, changes, text, new_size=None, formulas=None):
        changes = [change for change in changes if change[2] != change[3]]
        if formulas is None:
            formulas = self.formulas_after_edit(changes)
        old_size = (self.rowCount(), self.columnCount())
        grows = new_size is not None and new_size != old_size
        if not changes and not grows and formulas == self.formulas:
            return

        self.undo_stack.push(
            CellChangeCommand(
                self,
                changes,
                text,
                self.formulas,
                formulas,
                size_before=old_size if grows else None,
                size_after=new_size if grows else None,
            )
        )


    def formulas_after_edit(self, changes):
        edited = {column_letter(column) for _, column, _, _ in changes}
        return {k: v for k, v in self.formulas.items() if k not in edited}


    def keyPressEvent(self, event):
        is_editing = self.state() == QAbstractItemView.State.EditingState

        if event.key() == Qt.Key.Key_Backspace and not is_editing:
            self.clear_selected_cells("Delete")
            self.edit(self.currentIndex())
            return

        super().keyPressEvent(event)


    def delete_selection(self):
        self.clear_selected_cells("Delete")


    def clear_selected_cells(self, text):
        changes = [
            (item.row(), item.column(), item.text(), "")
            for item in self.selectedItems()
        ]
        self.apply_changes(changes, text)


    def selection_bounds(self):
        ranges = self.selectedRanges()
        if not ranges:
            current = self.currentIndex()
            return current.row(), current.column(), current.row(), current.column()

        top = min(r.topRow() for r in ranges)
        left = min(r.leftColumn() for r in ranges)
        bottom = max(r.bottomRow() for r in ranges)
        right = max(r.rightColumn() for r in ranges)
        return top, left, bottom, right


    def selected_block(self):
        top, left, bottom, right = self.selection_bounds()
        return [
            [self.cell_text(row, column) for column in range(left, right + 1)]
            for row in range(top, bottom + 1)
        ]


    def copy_selection(self):
        if self.selection_bounds()[0] < 0:
            return
        QApplication.clipboard().setText(to_clipboard_text(self.selected_block()))


    def cut_selection(self):
        self.copy_selection()
        self.clear_selected_cells("Cut")


    def paste(self):
        block = from_clipboard_text(QApplication.clipboard().text())
        top, left, _, _ = self.selection_bounds()
        if not block or top < 0:
            return

        if len(block) == 1 and len(block[0]) == 1 and len(self.selectedItems()) > 1:
            value = block[0][0]
            changes = [
                (item.row(), item.column(), item.text(), value)
                for item in self.selectedItems()
            ]
            self.apply_changes(changes, "Paste")
            return

        changes = [
            (
                top + row_offset,
                left + column_offset,
                self.cell_text(top + row_offset, left + column_offset),
                text,
            )
            for row_offset, values in enumerate(block)
            for column_offset, text in enumerate(values)
        ]
        needed_rows = top + len(block)
        needed_columns = left + max(len(row) for row in block)
        new_size = (
            max(self.rowCount(), needed_rows),
            max(self.columnCount(), needed_columns),
        )
        self.apply_changes(changes, "Paste", new_size)
