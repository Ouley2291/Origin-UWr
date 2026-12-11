def to_clipboard_text(rows):
    return "\n".join("\t".join(row) for row in rows) + "\n"


def from_clipboard_text(text):
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line.split("\t") for line in lines]
