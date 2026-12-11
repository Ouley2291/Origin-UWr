from dataclasses import dataclass, field

from .theme import (
    ACCENT,
    BACKGROUND,
    BORDER,
    BUTTON,
    FONT_SIZE,
    MUTED_TEXT,
    SURFACE,
    TEXT,
    mix,
)

APP_FONTS = ["Alata", "Segoe UI", "Noto Sans", "DejaVu Sans"]
REPORT_FONTS = ["Segoe UI", "Arial", "Noto Sans", "DejaVu Sans"]


@dataclass(frozen=True)
class PlotTheme:
    name: str
    data_color: str
    fit_color: str
    grid_color: str
    rc: dict = field(default_factory=dict)


    @property
    def background(self):
        return self.rc["figure.facecolor"]


APP_THEME = PlotTheme(
    name="App",
    data_color=TEXT,
    fit_color=ACCENT,
    grid_color=mix(SURFACE, TEXT, 0.10),
    rc={
        "font.family": "sans-serif",
        "font.sans-serif": APP_FONTS,
        "font.size": FONT_SIZE,
        "text.color": TEXT,
        "figure.facecolor": BACKGROUND,
        "axes.facecolor": SURFACE,
        "axes.edgecolor": BORDER,
        "axes.labelcolor": TEXT,
        "axes.titlecolor": TEXT,
        "axes.titleweight": "normal",
        "axes.titlesize": "large",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": BORDER,
        "ytick.color": BORDER,
        "xtick.labelcolor": MUTED_TEXT,
        "ytick.labelcolor": MUTED_TEXT,
        "legend.frameon": False,
    },
)

REPORT_THEME = PlotTheme(
    name="White (report)",
    data_color="#000000",
    fit_color=BUTTON,
    grid_color="#DDDDDD",
    rc={
        "font.family": "sans-serif",
        "font.sans-serif": REPORT_FONTS,
        "font.size": FONT_SIZE,
        "text.color": "#000000",
        "figure.facecolor": "#FFFFFF",
        "axes.facecolor": "#FFFFFF",
        "axes.edgecolor": "#000000",
        "axes.labelcolor": "#000000",
        "axes.titlecolor": "#000000",
        "axes.titleweight": "normal",
        "axes.titlesize": "large",
        "axes.spines.top": True,
        "axes.spines.right": True,
        "xtick.color": "#000000",
        "ytick.color": "#000000",
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.top": True,
        "ytick.right": True,
        "legend.frameon": True,
        "legend.edgecolor": "#000000",
        "legend.fancybox": False,
    },
)

PLOT_THEMES = {theme.name: theme for theme in (APP_THEME, REPORT_THEME)}
DEFAULT_PLOT_THEME = APP_THEME.name
