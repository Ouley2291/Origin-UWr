from origin_uwr.core import Dataset, read_csv, write_csv


def test_reads_comma_separated(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("x,y\n1,2\n3,4\n", encoding="utf-8")

    dataset = read_csv(path)

    assert dataset.header == ["x", "y"]
    assert dataset.rows == [["1", "2"], ["3", "4"]]


def test_reads_semicolon_with_decimal_comma(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("t;U\n0,1;1,5\n0,2;1,7\n", encoding="utf-8")

    dataset = read_csv(path)

    assert dataset.header == ["t", "U"]
    assert dataset.numeric_column(1).tolist() == [1.5, 1.7]


def test_empty_file_gives_empty_dataset(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("", encoding="utf-8")

    dataset = read_csv(path)

    assert dataset.row_count == 0
    assert dataset.column_count == 0


def test_remembers_delimiter(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("t;U\n1;2\n", encoding="utf-8")

    assert read_csv(path).delimiter == ";"


def test_write_then_read_gives_same_data(tmp_path):
    path = tmp_path / "out.csv"
    original = Dataset(
        header=["czas [s]", "napięcie"],
        rows=[["0,1", "1,5"], ["0,2", 'z "cudzysłowem"']],
        delimiter=";",
    )

    write_csv(path, original)

    assert read_csv(path) == original
