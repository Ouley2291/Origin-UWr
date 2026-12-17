import hashlib
from pathlib import Path

TRUST_KEY = "projects/trusted"


def text_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def path_key(path):
    return f"{TRUST_KEY}/{text_hash(str(Path(path).resolve()).lower())}"


def trust_project(settings, path, text):
    settings.setValue(path_key(path), text_hash(text))


def is_trusted(settings, path, text):
    return settings.value(path_key(path)) == text_hash(text)
