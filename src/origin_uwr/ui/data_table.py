import math
import re

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QPen, QUndoStack
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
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
    calculate_cell,
    calculate_sheet,
    cell_key,
    column_index,
    column_letter,
    evaluate_formula,
    extend_columns,
    formula_inputs,
    from_clipboard_text,
    is_constant_entry,
    normalize_formula,
    number_text,
    parse_entry,
    parse_number,
    split_key,
    to_clipboard_text,
    with_inputs,
)
from .column_dialog import ColumnDialog
from .propagation_dialog import PropagationDialog
from .table_commands import CellChangeCommand, RenameColumnCommand
from .theme import ACCENT, RANGE_SELECTION

DEFAULT_ROWS = 100
DEFAULT_COLUMNS = 52
CURRENT_CELL_BORDER = 2
MAX_HEADER_FORMULA = 20
MAX_ROWS = 1_000_000
ERROR_TEXT = "#ERROR"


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
        if not self.table.is_new_entry(
            index.row(), index.column(), editor.text(), self.editor_text(index)
        ):
            return
        try:
            self.table.enter_text(index.row(), index.column(), editor.text())
        except FormulaError as error:
            QMessageBox.warning(self.table, "Formula", str(error))


    def setEditorData(self, editor, index):
        editor.setText(self.editor_text(index))


    def editor_text(self, index):
        text = self.table.entry_text(index.row(), index.column())
        return text if text.startswith("=") else index.data() or ""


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
    table_replaced = Signal()
    column_renamed = Signal(int, str, str)

    def __init__(self, rows=DEFAULT_ROWS, columns=DEFAULT_COLUMNS, parent=None):
        super().__init__(parent)
        self.default_rows = rows
        self.default_columns = columns
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setItemDelegate(CellDelegate(self))
        self.undo_stack = QUndoStack(self)
        self.formulas = {}
        self.horizontalHeader().sectionDoubleClicked.connect(self.edit_column)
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
        self.column_action = QAction("Column &name and formula…", self)
        self.column_action.triggered.connect(self.edit_current_column)
        self.addAction(self.column_action)
        self.propagation_action = QAction("Propagate &uncertainty…", self)
        self.propagation_action.triggered.connect(self.propagate_uncertainty)
        self.addAction(self.propagation_action)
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


    def show_dataset(self, dataset, formulas=None):
        self.undo_stack.clear()
        self.clear()
        self.formulas = dict(formulas or {})
        formula_rows, formula_columns = self.formula_grid_size()
        self.setRowCount(max(self.default_rows, dataset.row_count, formula_rows))
        self.setColumnCount(
            max(self.default_columns, dataset.column_count, formula_columns)
        )
        self.column_titles = [
            dataset.column_title(i) for i in range(dataset.column_count)
        ]
        self.update_headers()
        self.update_row_numbers()
        self.fill_cells(dataset.rows)
        self.fit_column_widths()
        self.setCurrentCell(0, 0)
        self.table_replaced.emit()


    def formula_grid_size(self):
        cells = [split_key(key) for key in self.formulas]
        rows = max(((row or 0) + 1 for _, row in cells), default=0)
        columns = max((column_index(name) + 1 for name, _ in cells), default=0)
        return min(rows, MAX_ROWS), columns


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
            if split_key(name)[1] is not None:
                continue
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
        return [self.column_name(i) for i in range(self.columnCount())]


    def column_name(self, index):
        return self.column_title(index) or column_letter(index)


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


    def filled_columns(self):
        columns = {}
        for index in range(self.columnCount()):
            texts = self.column_texts(index)
            if not any(texts):
                continue
            name = column_letter(index)
            values = np.array([parse_number(text) for text in texts], dtype=float)
            aligned = align_columns({name: values})[name]
            if len(aligned):
                columns[name] = aligned
        return columns


    def write_columns(self, columns, new_formulas=None, text="Edit plot code"):
        new_formulas = new_formulas or {}
        changes = []
        for name, values in columns.items():
            changes += self.column_changes(column_index(name), values)

        formulas = self.formulas_after_edit(changes)
        for name in columns:
            formulas.pop(name, None)
        for key, formula in new_formulas.items():
            formulas = self.add_formula(formulas, key, formula)

        self.check_formulas(formulas, new_formulas, columns)
        changes += self.cleared_cells(new_formulas, changes)
        lengths = [len(values) for values in columns.values()]
        lengths += [(split_key(key)[1] or 0) + 1 for key in new_formulas]
        rows = max([self.rowCount(), *lengths])
        self.apply_changes(changes, text, (rows, self.columnCount()), formulas)


    @staticmethod
    def add_formula(formulas, key, formula):
        name, row = split_key(key)
        if row is None:
            kept = {k: v for k, v in formulas.items() if split_key(k)[0] != name}
        else:
            kept = {k: v for k, v in formulas.items() if k != name}
        return {**kept, key: formula}


    def check_formulas(self, formulas, new_formulas, columns):
        if not new_formulas:
            return
        last_row = max((split_key(key)[1] or 0) for key in new_formulas)
        data = self.formula_data(formulas, columns, last_row + 1)
        results = calculate_sheet(formulas, data)
        for key in new_formulas:
            if isinstance(results[key], FormulaError):
                raise results[key]


    def formula_data(self, formulas, columns=None, row_count=0):
        columns = columns or {}
        names = {split_key(key)[0] for key in formulas}
        for formula in formulas.values():
            names |= formula_inputs(formula)

        data = {}
        for name in names:
            index = column_index(name)
            if index >= self.columnCount():
                continue
            values = columns.get(name)
            if values is None:
                values = [parse_number(text) for text in self.column_texts(index)]
            data[name] = np.array(values, dtype=float)

        longest = max([self.rowCount(), row_count, *map(len, data.values())])
        return extend_columns(data, longest)


    def cleared_cells(self, formulas, changes):
        changed = {(row, column) for row, column, _, _ in changes}
        return [
            (row, column, self.cell_text(row, column), "")
            for row, column in self.formula_cells(formulas)
            if (row, column) not in changed and self.cell_text(row, column)
        ]


    def formula_cells(self, keys):
        for key in keys:
            name, row = split_key(key)
            rows = range(self.rowCount()) if row is None else [row]
            for number in rows:
                yield number, column_index(name)


    def clear_formula_cells(self, keys):
        for row, column in self.formula_cells(keys):
            self.set_cell_text(row, column, "")


    def column_changes(self, column, values, keep_text=True, decimal_comma=None):
        texts = self.column_texts(column)
        if decimal_comma is None:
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
        if not self.formulas:
            return
        results = calculate_sheet(self.formulas, self.formula_data(self.formulas))
        commas = {}
        for key, result in results.items():
            name, row = split_key(key)
            names = {name, *formula_inputs(self.formulas[key])}
            for source in names - commas.keys():
                commas[source] = self.uses_decimal_comma(source)
            decimal_comma = any(commas[source] for source in names)
            self.show_result(column_index(name), row, result, decimal_comma)


    def uses_decimal_comma(self, name):
        index = column_index(name)
        return index < self.columnCount() and any(
            "," in text for text in self.column_texts(index)
        )


    def show_result(self, column, row, result, decimal_comma):
        failed = isinstance(result, FormulaError)
        if row is not None:
            text = ERROR_TEXT if failed else number_text(result, decimal_comma)
            self.set_cell_text(row, column, text)
            return

        values = [] if failed else result
        if len(values) > self.rowCount():
            self.resize_grid(len(values), self.columnCount())
        changes = self.column_changes(column, values, False, decimal_comma)
        for changed_row, _, _, text in changes:
            self.set_cell_text(changed_row, column, text)


    def edit_current_column(self):
        if self.currentColumn() >= 0:
            self.edit_column(self.currentColumn())


    def edit_column(self, column):
        self.create_column_dialog(column).exec()


    def create_column_dialog(self, column):
        name = column_letter(column)
        title = self.column_title(column)
        formula = self.formulas.get(name, "")

        def save(new_title, new_formula):
            if new_formula.strip() != formula:
                self.set_formula(name, new_formula)
            self.rename_column(column, new_title)

        return ColumnDialog(name, title, formula, save, self)


    def rename_column(self, column, title):
        title = " ".join(title.split())
        if title == column_letter(column):
            title = ""
        old_title = self.column_title(column)
        if title != old_title:
            self.undo_stack.push(RenameColumnCommand(self, column, old_title, title))


    def set_column_title(self, column, title):
        old_name = self.column_name(column)
        missing = column + 1 - len(self.column_titles)
        self.column_titles += [""] * missing
        self.column_titles[column] = title

        self.update_headers()
        width = self.horizontalHeader().sectionSizeHint(column)
        self.setColumnWidth(column, max(self.columnWidth(column), width))
        self.column_renamed.emit(column, old_name, self.column_name(column))


    def propagate_uncertainty(self):
        if not any(split_key(key)[1] is None for key in self.formulas):
            QMessageBox.information(
                self,
                "Propagate uncertainty",
                "Calculate a column first, for example C = A * B.",
            )
            return
        PropagationDialog(self, self).exec()


    def write_uncertainty(self, name, target, formula):
        letter = column_letter(target)
        if letter in with_inputs([name], self.formulas):
            raise FormulaError(f"{name} is calculated from {letter}, use another column")
        if letter in formula_inputs(formula):
            raise FormulaError(f"{letter} holds an uncertainty, use another column")

        title = f"Δ{self.column_name(column_index(name))}"
        self.undo_stack.beginMacro("Propagate uncertainty")
        try:
            self.set_formula(letter, formula)
            self.rename_column(target, title)
        finally:
            self.undo_stack.endMacro()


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
        edited |= {
            cell_key(column_letter(column), row) for row, column, _, _ in changes
        }
        return {k: v for k, v in self.formulas.items() if k not in edited}


    def entry_text(self, row, column):
        name = column_letter(column)
        if name in self.formulas:
            return f"{name} = {self.formulas[name]}"
        formula = self.formulas.get(cell_key(name, row))
        return f"= {formula}" if formula else self.cell_text(row, column)


    def is_new_entry(self, row, column, text, shown_text):
        if text != shown_text:
            return True
        name = column_letter(column)
        has_formula = name in self.formulas or cell_key(name, row) in self.formulas
        return not has_formula and parse_entry(text)[1] is not None


    def enter_text(self, row, column, text):
        target, formula = parse_entry(text)
        if formula is None:
            self.enter_value(row, column, text)
        else:
            self.enter_formula(target or cell_key(column_letter(column), row), formula)


    def enter_value(self, row, column, text):
        changes = [(row, column, self.cell_text(row, column), text)]
        real_changes = [change for change in changes if change[2] != change[3]]
        formulas = self.formulas_after_edit(real_changes)
        formulas.pop(cell_key(column_letter(column), row), None)
        rows = max(self.rowCount(), row + 1)
        self.apply_changes(
            changes, "Edit cell", (rows, self.columnCount()), formulas
        )


    def enter_formula(self, key, formula):
        name, row = split_key(key)
        if column_index(name) >= self.columnCount():
            raise FormulaError(f"There is no column {name}")
        if row is None:
            self.set_formula(name, formula)
            return
        if row >= MAX_ROWS:
            raise FormulaError(f"Row {row} is too far, the limit is {MAX_ROWS - 1}")
        if not is_constant_entry(formula):
            self.write_columns({}, {key: formula}, "Set cell formula")
            return
        value = evaluate_formula(formula, {})
        if not isinstance(value, str):
            value = number_text(
                calculate_cell(formula, {}), self.uses_decimal_comma(name)
            )
        self.enter_value(row, column_index(name), value)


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
        formulas = self.formulas_after_edit(
            [change for change in changes if change[2]]
        )
        for index in self.selectedIndexes():
            formulas.pop(cell_key(column_letter(index.column()), index.row()), None)
        self.apply_changes(changes, text, formulas=formulas)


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
