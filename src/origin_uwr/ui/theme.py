from pathlib import Path

from matplotlib import font_manager
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette

FONTS_DIR = Path(__file__).resolve().parent.parent / "resources" / "fonts"

NAVY = "#011627"
WHITE = "#FDFFFC"
TEAL = "#2EC4B6"

UI_FONTS = ["Alata", "Segoe UI Variable Text", "Noto Sans", "Segoe UI"]
MONO_FONTS = ["Cascadia Mono", "JetBrains Mono", "Consolas", "DejaVu Sans Mono"]
FONT_SIZE = 10


def mix(color, other, amount):
    first = QColor(color)
    second = QColor(other)
    red = round(first.red() + (second.red() - first.red()) * amount)
    green = round(first.green() + (second.green() - first.green()) * amount)
    blue = round(first.blue() + (second.blue() - first.blue()) * amount)
    return QColor(red, green, blue).name()


BACKGROUND = NAVY
TEXT = WHITE
ACCENT = TEAL

SURFACE = mix(BACKGROUND, TEXT, 0.05)
HEADER = mix(BACKGROUND, TEXT, 0.10)
BORDER = mix(BACKGROUND, TEXT, 0.20)
MUTED_TEXT = mix(TEXT, BACKGROUND, 0.40)
SELECTION = mix(ACCENT, BACKGROUND, 0.55)
RANGE_SELECTION = mix(SURFACE, ACCENT, 0.15)
BUTTON = mix(ACCENT, BACKGROUND, 0.35)
BUTTON_HOVER = mix(ACCENT, BACKGROUND, 0.20)
BUTTON_PRESSED = mix(ACCENT, BACKGROUND, 0.50)
BUTTON_TEXT = TEXT
ERROR = "#FF8A80"
ERROR_LINE = mix(BACKGROUND, ERROR, 0.30)



def apply_theme(app):
    app.setStyle("Fusion")
    load_bundled_fonts()
    app.setFont(ui_font())
    app.setPalette(create_palette())
    app.setStyleSheet(font_style_sheet() + STYLE_SHEET)


def load_bundled_fonts():
    for path in sorted(FONTS_DIR.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(path))
        font_manager.fontManager.addfont(str(path))


def first_installed(candidates):
    installed = set(QFontDatabase.families())
    for family in candidates:
        if family in installed:
            return family
    return candidates[-1]


def ui_font():
    return QFont(first_installed(UI_FONTS), FONT_SIZE)


def mono_font():
    return QFont(first_installed(MONO_FONTS), FONT_SIZE)


def font_style_sheet():
    ui_family = first_installed(UI_FONTS)
    mono_family = first_installed(MONO_FONTS)
    return f"""
QWidget {{
    font-family: "{ui_family}";
    font-size: {FONT_SIZE}pt;
}}
QPlainTextEdit, QLineEdit#formulaEdit {{
    font-family: "{mono_family}";
}}
"""


def create_palette():
    palette = QPalette()
    roles = {
        QPalette.ColorRole.Window: BACKGROUND,
        QPalette.ColorRole.WindowText: TEXT,
        QPalette.ColorRole.Base: SURFACE,
        QPalette.ColorRole.AlternateBase: HEADER,
        QPalette.ColorRole.Text: TEXT,
        QPalette.ColorRole.Button: HEADER,
        QPalette.ColorRole.ButtonText: TEXT,
        QPalette.ColorRole.BrightText: ACCENT,
        QPalette.ColorRole.Highlight: SELECTION,
        QPalette.ColorRole.HighlightedText: TEXT,
        QPalette.ColorRole.ToolTipBase: HEADER,
        QPalette.ColorRole.ToolTipText: TEXT,
        QPalette.ColorRole.PlaceholderText: MUTED_TEXT,
        QPalette.ColorRole.Light: BORDER,
        QPalette.ColorRole.Midlight: BORDER,
        QPalette.ColorRole.Mid: BORDER,
        QPalette.ColorRole.Dark: BACKGROUND,
        QPalette.ColorRole.Shadow: BACKGROUND,
    }
    for role, color in roles.items():
        palette.setColor(role, QColor(color))
    return palette


STYLE_SHEET = f"""
QMenuBar {{
    background: {BACKGROUND};
    color: {TEXT};
    padding: 2px 4px;
    border-bottom: 1px solid {BORDER};
}}
QMenuBar::item {{
    background: transparent;
    padding: 6px 12px;
    border-radius: 4px;
}}
QMenuBar::item:selected {{
    background: {ACCENT};
    color: {BACKGROUND};
}}
QMenu {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 28px 6px 16px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background: {SELECTION};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 4px 8px;
}}

QStatusBar {{
    background: {BACKGROUND};
    color: {MUTED_TEXT};
    border-top: 1px solid {BORDER};
}}

QToolTip {{
    background: {HEADER};
    color: {TEXT};
    border: 1px solid {BORDER};
    padding: 6px;
}}

QGroupBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
    margin-top: 16px;
    padding: 12px 8px 8px 8px;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: {ACCENT};
}}

QPushButton {{
    background: {BUTTON};
    color: {BUTTON_TEXT};
    border: none;
    border-radius: 6px;
    padding: 6px 16px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {BUTTON_HOVER};
}}
QPushButton:pressed {{
    background: {BUTTON_PRESSED};
}}

QLineEdit, QPlainTextEdit {{
    background: {BACKGROUND};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 4px 6px;
    selection-background-color: {SELECTION};
    selection-color: {TEXT};
}}
QLineEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {ACCENT};
}}

QComboBox {{
    background: {BACKGROUND};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    padding: 4px 6px;
}}
QComboBox:focus, QComboBox:on {{
    border: 1px solid {ACCENT};
}}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    selection-background-color: {SELECTION};
    selection-color: {TEXT};
    outline: none;
}}

QTableWidget {{
    background: {SURFACE};
    color: {TEXT};
    gridline-color: {BORDER};
    border: none;
    selection-background-color: transparent;
    selection-color: {TEXT};
}}
QTableWidget QLineEdit {{
    background: {SURFACE};
    border: 2px solid {ACCENT};
    border-radius: 0;
    padding: 0 2px;
}}
QHeaderView::section {{
    background: {HEADER};
    color: {TEXT};
    border: none;
    border-right: 1px solid {BORDER};
    border-bottom: 1px solid {BORDER};
    padding: 4px 6px;
}}
QHeaderView::section:checked {{
    background: {SELECTION};
    color: {TEXT};
}}
QTableCornerButton::section {{
    background: {HEADER};
    border: none;
    border-right: 1px solid {BORDER};
    border-bottom: 1px solid {BORDER};
}}

QScrollBar:vertical, QScrollBar:horizontal {{
    background: {BACKGROUND};
    border: none;
    margin: 0;
}}
QScrollBar:vertical {{
    width: 12px;
}}
QScrollBar:horizontal {{
    height: 12px;
}}
QScrollBar::handle {{
    background: {BORDER};
    border-radius: 4px;
    margin: 2px;
}}
QScrollBar::handle:vertical {{
    min-height: 24px;
}}
QScrollBar::handle:horizontal {{
    min-width: 24px;
}}
QScrollBar::handle:hover {{
    background: {MUTED_TEXT};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0;
    height: 0;
}}
QScrollBar::add-page, QScrollBar::sub-page {{
    background: none;
}}

QCheckBox {{
    spacing: 8px;
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border: 1px solid {MUTED_TEXT};
    border-radius: 3px;
    background: {BACKGROUND};
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}

QTabBar {{
    background: {BACKGROUND};
}}
QTabBar::tab {{
    background: {SURFACE};
    color: {MUTED_TEXT};
    border: 1px solid {BORDER};
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 6px 12px;
    margin-right: 2px;
}}
QTabBar::tab:hover {{
    color: {TEXT};
}}
QTabBar::tab:selected {{
    background: {HEADER};
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
}}
QToolButton#plotAreaButton {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    min-width: 24px;
    min-height: 22px;
    font-weight: 600;
}}
QToolButton#plotAreaButton:hover {{
    background: {BUTTON};
}}

QSplitter::handle {{
    background: {BACKGROUND};
}}
QSplitter::handle:hover {{
    background: {SELECTION};
}}
"""
