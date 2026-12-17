import datetime
import math
from pathlib import Path
from zipfile import BadZipFile

from openpyxl import load_workbook

from .columns import number_text, parse_number
from .csv_io import read_csv
from .dataset import Dataset

EXCEL_SUFFIXES = {".xlsx", ".xlsm"}


def read_tables(path):
    path = Path(path)
    if path.suffix.lower() in EXCEL_SUFFIXES:
        return read_excel(path)
    return {path.stem: read_csv(path)}


def read_excel(path):
    try:
        workbook = load_workbook(path, data_only=True)
    except (BadZipFile, KeyError, ValueError) as error:
        raise ValueError("This is not a valid Excel file") from error
    tables = {
        sheet.title: rows_to_dataset(sheet.iter_rows(values_only=True))
        for sheet in workbook.worksheets
    }
    if not tables:
        raise ValueError("This Excel file has no sheets with data")
    return tables


def rows_to_dataset(rows):
    rows = [[cell_text(value) for value in row] for row in rows]
    while rows and not any(rows[0]):
        rows.pop(0)
    header = rows.pop(0) if rows and is_header(rows[0]) else []
    return Dataset(header=header, rows=rows).trimmed()


def is_header(row):
    return any(text and math.isnan(parse_number(text)) for text in row)


def cell_text(value):
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return number_text(value)
    if isinstance(value, datetime.datetime) and value.time() == datetime.time():
        return value.date().isoformat()
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    return str(value).strip()


def unique_name(name, used):
    unique = name
    number = 2
    while unique in used:
        unique = f"{name} ({number})"
        number += 1
    return unique
