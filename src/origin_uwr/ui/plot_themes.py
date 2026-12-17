import json
from dataclasses import asdict, dataclass, fields, replace

from matplotlib.colors import is_color_like
from PySide6.QtCore import QObject, QSettings, Signal

from .theme import ACCENT, BACKGROUND, BORDER, BUTTON, SURFACE, TEXT, mix

FALLBACK_FONTS = ["Segoe UI", "Arial", "DejaVu Sans"]
CUSTOM_THEME_NAME = "Custom"
SETTINGS_KEY = "plot/custom_theme"


@dataclass(frozen=True)
class PlotTheme:
    name: str
    background: str
    plot_background: str
    text_color: str
    axis_color: str
    grid_color: str
    data_color: str
    fit_color: str
    font_family: str = "Segoe UI"
    font_size: int = 10
    data_line_width: float = 1.5
    fit_line_width: float = 2.5
    marker_size: float = 5.0
    show_grid: bool = True
    full_frame: bool = False
    ticks_inside: bool = False
    legend_frame: bool = False
    series_colors: tuple[str, ...] = (
        "#E76624",
        "#338CED",
        "#D28E05",
        "#E24D8B",
        "#9887EF",
    )


    def rc(self):
        tick_direction = "in" if self.ticks_inside else "out"
        return {
            "font.family": [self.font_family, *FALLBACK_FONTS],
            "font.size": self.font_size,
            "text.color": self.text_color,
            "figure.facecolor": self.background,
            "axes.facecolor": self.plot_background,
            "axes.edgecolor": self.axis_color,
            "axes.labelcolor": self.text_color,
            "axes.titlecolor": self.text_color,
            "axes.titlesize": "large",
            "axes.spines.top": self.full_frame,
            "axes.spines.right": self.full_frame,
            "xtick.color": self.axis_color,
            "ytick.color": self.axis_color,
            "xtick.labelcolor": self.text_color,
            "ytick.labelcolor": self.text_color,
            "xtick.direction": tick_direction,
            "ytick.direction": tick_direction,
            "xtick.top": self.full_frame and self.ticks_inside,
            "ytick.right": self.full_frame and self.ticks_inside,
            "legend.frameon": self.legend_frame,
            "legend.edgecolor": self.axis_color,
            "legend.facecolor": self.plot_background,
            "legend.fancybox": False,
        }


    def renamed(self, name):
        return replace(self, name=name)


APP_THEME = PlotTheme(
    name="App",
    background=BACKGROUND,
    plot_background=SURFACE,
    text_color=TEXT,
    axis_color=BORDER,
    grid_color=mix(SURFACE, TEXT, 0.10),
    data_color=TEXT,
    fit_color=ACCENT,
    font_family="Alata",
)

REPORT_THEME = PlotTheme(
    name="White (report)",
    background="#FFFFFF",
    plot_background="#FFFFFF",
    text_color="#000000",
    axis_color="#000000",
    grid_color="#DDDDDD",
    data_color="#000000",
    fit_color=BUTTON,
    full_frame=True,
    ticks_inside=True,
    legend_frame=True,
    series_colors=("#F47230", "#257DE0", "#F2A600", "#6A4CE2", "#EE7FAC"),
)

DARK_THEME = PlotTheme(
    name="Dark",
    background="#181818",
    plot_background="#202020",
    text_color="#E8E8E8",
    axis_color="#8A8A8A",
    grid_color="#333333",
    data_color="#4FC3F7",
    fit_color="#FFB74D",
    series_colors=("#E24D8B", "#0AAC23", "#9887EF", "#E76624", "#338CED"),
)

BUILT_IN_THEMES = {theme.name: theme for theme in (APP_THEME, REPORT_THEME, DARK_THEME)}
DEFAULT_PLOT_THEME = APP_THEME.name


def theme_to_json(theme):
    return json.dumps(asdict(theme))


def theme_from_json(text, fallback):
    try:
        data = json.loads(text)
    except (TypeError, ValueError):
        return fallback
    if not isinstance(data, dict):
        return fallback

    values = {}
    for field in fields(PlotTheme):
        default = getattr(fallback, field.name)
        value = data.get(field.name, default)
        if field.name == "series_colors":
            value = read_colors(value, default)
        values[field.name] = value if same_kind(value, default) else default
    return PlotTheme(**values)


def read_colors(value, default):
    is_valid = (
        isinstance(value, (list, tuple))
        and len(value) == len(default)
        and all(is_color_like(color) for color in value)
    )
    return tuple(value) if is_valid else default


def same_kind(value, default):
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return isinstance(value, type(default))


class ThemeLibrary(QObject):
    custom_theme_changed = Signal(object)

    def __init__(self, settings=None, parent=None):
        super().__init__(parent)
        self.settings = settings or QSettings("origin-uwr", "Origin UWr")
        self.custom = self.load_custom()


    def themes(self):
        return {**BUILT_IN_THEMES, CUSTOM_THEME_NAME: self.custom}


    def get(self, name):
        return self.themes().get(name, BUILT_IN_THEMES[DEFAULT_PLOT_THEME])


    def load_custom(self):
        fallback = APP_THEME.renamed(CUSTOM_THEME_NAME)
        theme = theme_from_json(self.settings.value(SETTINGS_KEY), fallback)
        return theme.renamed(CUSTOM_THEME_NAME)


    def set_custom(self, theme):
        self.custom = theme.renamed(CUSTOM_THEME_NAME)
        self.settings.setValue(SETTINGS_KEY, theme_to_json(self.custom))
        self.custom_theme_changed.emit(self.custom)
