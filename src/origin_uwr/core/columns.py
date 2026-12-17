import math

import numpy as np


def column_letter(index):
    letters = ""
    index += 1
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        letters = chr(ord("A") + remainder) + letters
    return letters


def column_index(letters):
    index = 0
    for letter in letters:
        index = index * 26 + ord(letter) - ord("A") + 1
    return index - 1


def parse_number(text):
    cleaned = text.strip().replace(" ", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return math.nan


def number_text(value, decimal_comma=False):
    value = float(value)
    if math.isnan(value):
        return ""
    if value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    text = repr(value)
    return text.replace(".", ",") if decimal_comma else text


def align_columns(columns):
    length = 0
    for values in columns.values():
        filled = np.flatnonzero(~np.isnan(values))
        if filled.size:
            length = max(length, filled[-1] + 1)

    aligned = {}
    for name, values in columns.items():
        aligned[name] = np.full(length, np.nan)
        count = min(length, len(values))
        aligned[name][:count] = values[:count]
    return aligned


def same_columns(first, second):
    return first.keys() == second.keys() and all(
        np.array_equal(first[name], second[name], equal_nan=True) for name in first
    )
