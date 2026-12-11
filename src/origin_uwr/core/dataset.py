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
class XYData:
    x: np.ndarray
    y: np.ndarray
    x_label: str
    y_label: str
    y_errors: np.ndarray | None = None


    @property
    def point_count(self):
        return len(self.x)


@dataclass
class Dataset:
    header: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    delimiter: str = ","


    @property
    def row_count(self):
        return len(self.rows)


    @property
    def column_count(self):
        return max([len(self.header), *(len(row) for row in self.rows)])


    def column_title(self, index):
        if index < len(self.header) and self.header[index] != column_letter(index):
            return self.header[index]
        return ""


    def column_name(self, index):
        if index < len(self.header) and self.header[index]:
            return self.header[index]
        return column_letter(index)


    def column_names(self):
        return [self.column_name(i) for i in range(self.column_count)]


    def trimmed(self):
        rows = [list(row) for row in self.rows]
        while rows and not any(cell.strip() for cell in rows[-1]):
            rows.pop()

        column_count = self.column_count
        while column_count > 0 and self.is_empty_column(column_count - 1, rows):
            column_count -= 1

        return Dataset(
            header=[self.column_title(i) for i in range(column_count)],
            rows=[row[:column_count] for row in rows],
            delimiter=self.delimiter,
        )


    def is_empty_column(self, index, rows):
        has_custom_name = self.column_name(index) != column_letter(index)
        has_values = any(index < len(row) and row[index].strip() for row in rows)
        return not has_custom_name and not has_values


    def column(self, index):
        return [row[index] if index < len(row) else "" for row in self.rows]


    def numeric_column(self, index):
        return np.array([parse_number(value) for value in self.column(index)])


    def xy_data(self, x_index, y_index, error_index=None):
        x = self.numeric_column(x_index)
        y = self.numeric_column(y_index)
        valid = ~np.isnan(x) & ~np.isnan(y)

        errors = None
        if error_index is not None:
            errors = self.numeric_column(error_index)
            valid &= ~np.isnan(errors)

        if not valid.any():
            raise ValueError(
                f"No numeric pairs in columns "
                f"'{self.column_name(x_index)}' and '{self.column_name(y_index)}'"
            )

        if errors is not None:
            errors = errors[valid]
            if np.any(errors <= 0):
                raise ValueError(
                    f"Uncertainties in column '{self.column_name(error_index)}' "
                    f"must be positive"
                )

        return XYData(
            x=x[valid],
            y=y[valid],
            x_label=self.column_name(x_index),
            y_label=self.column_name(y_index),
            y_errors=errors,
        )
