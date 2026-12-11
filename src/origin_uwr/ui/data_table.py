import csv

from PySide6.QtWidgets import QTableWidget, QTableWidgetItem


class DataTable(QTableWidget):
    def __init__(self, rows=100, columns=10, parent=None):
        super().__init__(parent)
        self.default_rows = rows
        self.default_columns = columns
        self.reset_table()


    def reset_table(self):
        self.clear()
        self.setRowCount(self.default_rows)
        self.setColumnCount(self.default_columns)
        self.set_default_headers()


    def set_default_headers(self):
        labels = [self.column_letter(i) for i in range(self.columnCount())]
        self.setHorizontalHeaderLabels(labels)


    @staticmethod
    def column_letter(index):
        letters = ""
        index += 1
        while index > 0:
            index, remainder = divmod(index - 1, 26)
            letters = chr(ord("A") + remainder) + letters
        return letters


    def load_csv(self, path):
        header, rows = self.read_csv(path)
        self.show_data(header, rows)


    def read_csv(self, path):
        with open(path, newline="", encoding="utf-8-sig") as file:
            sample = file.read(4096)
            file.seek(0)
            dialect = self.detect_dialect(sample)
            all_rows = list(csv.reader(file, dialect))

        if not all_rows:
            return [], []
        return all_rows[0], all_rows[1:]


    @staticmethod
    def detect_dialect(sample):
        try:
            return csv.Sniffer().sniff(sample, delimiters=",;\t")
        except csv.Error:
            return csv.excel


    def show_data(self, header, rows):
        column_count = max([len(header), *(len(row) for row in rows)])

        self.clear()
        self.setRowCount(len(rows))
        self.setColumnCount(column_count)
        self.set_headers(header)
        self.fill_cells(rows)
        self.resizeColumnsToContents()


    def set_headers(self, header):
        labels = [
            header[i] if i < len(header) and header[i] else self.column_letter(i)
            for i in range(self.columnCount())
        ]
        self.setHorizontalHeaderLabels(labels)


    def fill_cells(self, rows):
        for row_index, row in enumerate(rows):
            for column_index, value in enumerate(row):
                self.setItem(row_index, column_index, QTableWidgetItem(value))
