from origin_uwr.core import from_clipboard_text, to_clipboard_text


def test_block_becomes_tab_separated_lines():
    assert to_clipboard_text([["1", "2,5"], ["3", ""]]) == "1\t2,5\n3\t\n"


def test_reads_excel_text_with_windows_line_endings():
    text = "x\ty\r\n1\t10\r\n2\t20\r\n"

    assert from_clipboard_text(text) == [["x", "y"], ["1", "10"], ["2", "20"]]


def test_single_value_without_newline():
    assert from_clipboard_text("42") == [["42"]]


def test_empty_text_gives_no_rows():
    assert from_clipboard_text("") == []


def test_round_trip_keeps_empty_cells():
    block = [["a", "", "c"], ["", "", ""], ["1", "2", "3"]]

    assert from_clipboard_text(to_clipboard_text(block)) == block
