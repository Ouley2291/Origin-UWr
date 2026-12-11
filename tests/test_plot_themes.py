import json

import pytest
from PySide6.QtCore import QSettings

from origin_uwr.ui.plot_themes import (
    APP_THEME,
    CUSTOM_THEME_NAME,
    DARK_THEME,
    REPORT_THEME,
    ThemeLibrary,
    theme_from_json,
    theme_to_json,
)


@pytest.mark.parametrize("theme", [APP_THEME, REPORT_THEME, DARK_THEME])
def test_json_round_trip(theme):
    assert theme_from_json(theme_to_json(theme), APP_THEME) == theme


@pytest.mark.parametrize("text", [None, "", "not json", "[1, 2]"])
def test_broken_json_gives_fallback(text):
    assert theme_from_json(text, DARK_THEME) == DARK_THEME


def test_wrong_types_and_unknown_keys_are_ignored():
    text = json.dumps({"data_color": "#FF0000", "font_size": "big", "show_grid": 1, "extra": 5})

    theme = theme_from_json(text, REPORT_THEME)

    assert theme.data_color == "#FF0000"
    assert theme.font_size == REPORT_THEME.font_size
    assert theme.show_grid == REPORT_THEME.show_grid


def test_rc_follows_frame_options():
    assert REPORT_THEME.rc()["axes.spines.top"] is True
    assert REPORT_THEME.rc()["xtick.direction"] == "in"
    assert APP_THEME.rc()["axes.spines.top"] is False
    assert APP_THEME.rc()["font.family"][0] == "Alata"


def test_custom_theme_is_saved_between_sessions(tmp_path):
    path = str(tmp_path / "settings.ini")
    library = ThemeLibrary(QSettings(path, QSettings.Format.IniFormat))

    library.set_custom(DARK_THEME)
    library.settings.sync()
    reopened = ThemeLibrary(QSettings(path, QSettings.Format.IniFormat))

    assert reopened.custom.name == CUSTOM_THEME_NAME
    assert reopened.custom.data_color == DARK_THEME.data_color
    assert list(reopened.themes()) == ["App", "White (report)", "Dark", "Custom"]
