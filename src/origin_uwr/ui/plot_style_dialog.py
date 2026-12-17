from matplotlib import font_manager
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QSpinBox,
    QVBoxLayout,
)

from .color_button import ColorButton
from .plot_themes import CUSTOM_THEME_NAME, PlotTheme

COLOR_FIELDS = {
    "background": "Background",
    "plot_background": "Plot area",
    "text_color": "Text",
    "axis_color": "Axes and ticks",
    "grid_color": "Grid",
    "data_color": "Data",
    "fit_color": "Fit curve",
}

OPTION_FIELDS = {
    "show_grid": "Show grid",
    "full_frame": "Full frame (box)",
    "ticks_inside": "Ticks inside",
    "legend_frame": "Legend frame",
}

PRESET_PLACEHOLDER = "Choose a preset…"


def available_fonts():
    return sorted({font.name for font in font_manager.fontManager.ttflist})


class PlotStyleDialog(QDialog):
    preview_changed = Signal(object)

    def __init__(self, theme, presets, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Customize plot")
        self.presets = presets
        self.loading = False

        self.create_widgets()
        self.create_layout()
        self.show_theme(theme)
        self.connect_signals()


    def create_widgets(self):
        self.preset_combo = QComboBox()
        self.preset_combo.addItem(PRESET_PLACEHOLDER)
        self.preset_combo.addItems(self.presets.keys())

        self.color_buttons = {
            name: ColorButton("#000000", label) for name, label in COLOR_FIELDS.items()
        }

        self.font_combo = QComboBox()
        self.font_combo.addItems(available_fonts())
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 24)
        self.font_size_spin.setSuffix(" pt")

        self.data_width_spin = self.create_width_spin()
        self.fit_width_spin = self.create_width_spin()
        self.marker_size_spin = QDoubleSpinBox()
        self.marker_size_spin.setRange(1, 15)
        self.marker_size_spin.setSingleStep(1)

        self.option_boxes = {
            name: QCheckBox(label) for name, label in OPTION_FIELDS.items()
        }

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )


    @staticmethod
    def create_width_spin():
        spin = QDoubleSpinBox()
        spin.setRange(0.5, 6)
        spin.setSingleStep(0.5)
        spin.setSuffix(" pt")
        return spin


    def create_layout(self):
        start_form = QFormLayout()
        start_form.addRow("Start from:", self.preset_combo)

        columns = QHBoxLayout()
        columns.addWidget(self.create_color_group())

        right_column = QVBoxLayout()
        right_column.addWidget(self.create_text_group())
        right_column.addWidget(self.create_lines_group())
        right_column.addWidget(self.create_options_group())
        right_column.addStretch()
        columns.addLayout(right_column)

        layout = QVBoxLayout(self)
        layout.addLayout(start_form)
        layout.addLayout(columns)
        layout.addWidget(self.buttons)


    def create_color_group(self):
        group = QGroupBox("Colors")
        form = QFormLayout(group)
        for name, label in COLOR_FIELDS.items():
            form.addRow(f"{label}:", self.color_buttons[name])
        return group


    def create_text_group(self):
        group = QGroupBox("Text")
        form = QFormLayout(group)
        form.addRow("Font:", self.font_combo)
        form.addRow("Size:", self.font_size_spin)
        return group


    def create_lines_group(self):
        group = QGroupBox("Lines and markers")
        form = QFormLayout(group)
        form.addRow("Data line:", self.data_width_spin)
        form.addRow("Fit line:", self.fit_width_spin)
        form.addRow("Marker size:", self.marker_size_spin)
        return group


    def create_options_group(self):
        group = QGroupBox("Frame")
        column = QVBoxLayout(group)
        for box in self.option_boxes.values():
            column.addWidget(box)
        return group


    def connect_signals(self):
        self.preset_combo.activated.connect(self.apply_preset)
        for button in self.color_buttons.values():
            button.color_changed.connect(self.on_changed)
        self.font_combo.currentTextChanged.connect(self.on_changed)
        for spin in (
            self.font_size_spin,
            self.data_width_spin,
            self.fit_width_spin,
            self.marker_size_spin,
        ):
            spin.valueChanged.connect(self.on_changed)
        for box in self.option_boxes.values():
            box.toggled.connect(self.on_changed)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)


    def show_theme(self, theme):
        self.loading = True
        self.series_colors = theme.series_colors

        for name, button in self.color_buttons.items():
            button.set_color(getattr(theme, name))

        if self.font_combo.findText(theme.font_family) < 0:
            self.font_combo.addItem(theme.font_family)
        self.font_combo.setCurrentText(theme.font_family)
        self.font_size_spin.setValue(theme.font_size)

        self.data_width_spin.setValue(theme.data_line_width)
        self.fit_width_spin.setValue(theme.fit_line_width)
        self.marker_size_spin.setValue(theme.marker_size)

        for name, box in self.option_boxes.items():
            box.setChecked(getattr(theme, name))

        self.loading = False


    def apply_preset(self, index):
        name = self.preset_combo.itemText(index)
        if name not in self.presets:
            return
        self.show_theme(self.presets[name])
        self.preset_combo.setCurrentIndex(0)
        self.on_changed()


    def on_changed(self, *args):
        if not self.loading:
            self.preview_changed.emit(self.theme())


    def theme(self):
        colors = {name: button.color() for name, button in self.color_buttons.items()}
        options = {name: box.isChecked() for name, box in self.option_boxes.items()}
        return PlotTheme(
            name=CUSTOM_THEME_NAME,
            font_family=self.font_combo.currentText(),
            font_size=self.font_size_spin.value(),
            data_line_width=self.data_width_spin.value(),
            fit_line_width=self.fit_width_spin.value(),
            marker_size=self.marker_size_spin.value(),
            series_colors=self.series_colors,
            **colors,
            **options,
        )
