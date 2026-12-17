import math
from dataclasses import dataclass, field

import numpy as np

from .columns import align_columns, column_letter, parse_number


@dataclass
class XYData:
    x: np.ndarray
    y: np.ndarray
    x_label: str
    y_label: str
    x_errors: np.ndarray | None = None
    y_errors: np.ndarray | None = None


    @property
    def point_count(self):
        return len(self.x)


@dataclass
class PlotData:
    columns: dict[str, np.ndarray]
    x: str
    y: str
    x_label: str
    y_label: str
    x_error: str | float | None = None
    y_error: str | float | None = None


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


    def xy_data(self, x_index, y_index, x_error=None, y_error=None):
        x = self.numeric_column(x_index)
        y = self.numeric_column(y_index)
        x_errors = self.uncertainty_values(x_error, "X")
        y_errors = self.uncertainty_values(y_error, "Y")

        valid = ~np.isnan(x) & ~np.isnan(y)
        for errors in (x_errors, y_errors):
            if errors is not None:
                valid &= ~np.isnan(errors)

        if not valid.any():
            raise ValueError(
                f"No numeric pairs in columns "
                f"'{self.column_name(x_index)}' and '{self.column_name(y_index)}'"
            )

        return XYData(
            x=x[valid],
            y=y[valid],
            x_label=self.column_name(x_index),
            y_label=self.column_name(y_index),
            x_errors=self.positive_only(x_errors, valid, "X"),
            y_errors=self.positive_only(y_errors, valid, "Y"),
        )


    def plot_data(self, x_index, y_index, x_error=None, y_error=None):
        indices = {x_index, y_index}
        for error in (x_error, y_error):
            if error is not None and error.column is not None:
                indices.add(error.column)

        columns = {
            column_letter(index): self.numeric_column(index)
            for index in sorted(indices)
        }
        return PlotData(
            columns=align_columns(columns),
            x=column_letter(x_index),
            y=column_letter(y_index),
            x_label=self.column_name(x_index),
            y_label=self.column_name(y_index),
            x_error=self.error_source(x_error),
            y_error=self.error_source(y_error),
        )


    @staticmethod
    def error_source(uncertainty):
        if uncertainty is None:
            return None
        if uncertainty.column is not None:
            return column_letter(uncertainty.column)
        return uncertainty.value


    def uncertainty_values(self, uncertainty, axis):
        if uncertainty is None or not uncertainty.is_set:
            return None
        if uncertainty.column is not None:
            return self.numeric_column(uncertainty.column)
        if math.isnan(uncertainty.value) or uncertainty.value <= 0:
            raise ValueError(f"{axis} uncertainty must be a positive number")
        return np.full(self.row_count, uncertainty.value)


    @staticmethod
    def positive_only(errors, valid, axis):
        if errors is None:
            return None
        errors = errors[valid]
        if np.any(errors <= 0):
            raise ValueError(f"{axis} uncertainties must be positive")
        return errors
