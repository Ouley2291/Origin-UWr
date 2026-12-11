import csv

from .dataset import Dataset


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        sample = file.read(4096)
        file.seek(0)
        dialect = detect_dialect(sample)
        all_rows = list(csv.reader(file, dialect))

    if not all_rows:
        return Dataset()
    return Dataset(header=all_rows[0], rows=all_rows[1:])


def detect_dialect(sample):
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t")
    except csv.Error:
        return csv.excel
