from PySide6.QtGui import QUndoCommand


class CellChangeCommand(QUndoCommand):
    def __init__(
        self,
        table,
        changes,
        text,
        formulas_before,
        formulas_after,
        size_before=None,
        size_after=None,
    ):
        super().__init__(text)
        self.table = table
        self.changes = changes
        self.formulas_before = formulas_before
        self.formulas_after = formulas_after
        self.size_before = size_before
        self.size_after = size_after


    def redo(self):
        if self.size_after:
            self.table.resize_grid(*self.size_after)
        self.table.set_formulas(self.formulas_after)
        self.table.write_cells(
            [(row, column, new) for row, column, _, new in self.changes]
        )


    def undo(self):
        added = self.formulas_after.keys() - self.formulas_before.keys()
        self.table.clear_formula_cells(added)
        self.table.set_formulas(self.formulas_before)
        self.table.write_cells(
            [(row, column, old) for row, column, old, _ in self.changes]
        )
        if self.size_before:
            self.table.resize_grid(*self.size_before)
