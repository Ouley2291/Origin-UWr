import csv

from .dataset import Dataset


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        sample = file.read(4096)
        file.seek(0)
        delimiter = detect_delimiter(sample)
        all_rows = list(csv.reader(file, delimiter=delimiter))

    if not all_rows:
        return Dataset(delimiter=delimiter)
    return Dataset(header=all_rows[0], rows=all_rows[1:], delimiter=delimiter)


def write_csv(path, dataset):
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file, delimiter=dataset.delimiter)
        writer.writerow(dataset.header)
        writer.writerows(dataset.rows)


def detect_delimiter(sample):
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        return ","
