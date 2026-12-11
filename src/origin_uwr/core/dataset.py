import math
from dataclasses import dataclass, field

import numpy as np


def column_letter(index):
    letters = ""
    index += 1
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def parse_number(text):
    cleaned = text.strip().replace(" ", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return math.nan


@dataclass
class Dataset:
    header: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)


    @property
    def row_count(self):
        return len(self.rows)


    @property
    def column_count(self):
        return max([len(self.header), *(len(row) for row in self.rows)])


    def column_name(self, index):
        if index < len(self.header) and self.header[index]:
            return self.header[index]
        return column_letter(index)


    def column_names(self):
        return [self.column_name(i) for i in range(self.column_count)]


    def column(self, index):
        return [row[index] if index < len(row) else "" for row in self.rows]


    def numeric_column(self, index):
        return np.array([parse_number(value) for value in self.column(index)])


    def xy_data(self, x_index, y_index):
        x = self.numeric_column(x_index)
        y = self.numeric_column(y_index)
        valid = ~np.isnan(x) & ~np.isnan(y)

        if not valid.any():
            raise ValueError(
                f"No numeric pairs in columns "
                f"'{self.column_name(x_index)}' and '{self.column_name(y_index)}'"
            )
        return x[valid], y[valid]
