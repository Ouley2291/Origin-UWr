import os
import subprocess
import sys

import numpy as np
import pytest
from matplotlib.figure import Figure

from origin_uwr.core import (
    MODELS,
    FitResult,
    PlotCodeError,
    XYData,
    generate_plot_code,
    run_plot_code,
    standalone_script,
)
from origin_uwr.ui.plot_canvas import PlotCanvas
from origin_uwr.ui.plot_code_dialog import PlotCodeDialog
from origin_uwr.ui.plot_themes import APP_THEME, REPORT_THEME

STYLE = {"linestyle": "", "marker": "o"}


def sample_data(**errors):
    x = np.linspace(1, 3, 9)
    return XYData(x, 2 * x, 'It\'s "U"', "I\\n [mA]", **errors)


def run(code, data=None):
    figure = Figure()
    axes = figure.add_subplot()
    run_plot_code(code, figure, axes, APP_THEME, data)
    return axes


@pytest.mark.parametrize("model", MODELS.values(), ids=lambda model: model.name)
def test_generated_fit_curve_matches_model(model):
    parameters = np.array([1.5, 2.0, 0.7])[: len(model.parameter_names)]
    result = FitResult(model, parameters, parameters, 1.0)

    axes = run(generate_plot_code(sample_data(), STYLE, result), sample_data())

    x, y = axes.lines[1].get_data()
    np.testing.assert_allclose(y, result.evaluate(x))


def test_generated_code_keeps_labels_and_style():
    axes = run(generate_plot_code(sample_data(), STYLE), sample_data())

    assert axes.get_xlabel() == 'It\'s "U"'
    assert axes.get_ylabel() == "I\\n [mA]"
    assert axes.lines[0].get_marker() == "o"


def test_generated_code_draws_error_bars():
    data = sample_data(y_errors=np.full(9, 0.1))
    axes = run(generate_plot_code(data, STYLE), data)
    assert len(axes.containers) == 1


@pytest.mark.parametrize(
    ("code", "line"),
    [("x = 1\nax.plot(", 2), ("\n\nax.plot(missing)", 3), ("exit()", 1)],
)
def test_errors_report_line(code, line):
    with pytest.raises(PlotCodeError) as caught:
        run(code)
    assert caught.value.line == line


def test_code_cannot_change_original_data():
    data = sample_data()
    run("x *= 100", data)
    assert data.x[0] == 1


def test_canvas_keeps_last_working_code(qapp):
    canvas = PlotCanvas()
    canvas.plot(sample_data())
    canvas.apply_code("ax.set_title('Mine')")

    for broken in ("ax.nothing()", "ax.set_title(r'$\\broken$')"):
        with pytest.raises(PlotCodeError):
            canvas.apply_code(broken)
        assert canvas.axes.get_title() == "Mine"

    canvas.set_plot_theme(REPORT_THEME)
    assert canvas.axes.get_title() == "Mine"


def test_dialog_runs_resets_and_follows_plot(qapp):
    canvas = PlotCanvas()
    canvas.plot(sample_data())
    dialog = PlotCodeDialog(canvas)

    assert not dialog.has_pending_changes
    dialog.editor.set_code("ax.set_title('Mine')")
    assert dialog.has_pending_changes
    dialog.run_button.click()
    assert canvas.axes.get_title() == "Mine"
    assert canvas.has_custom_code

    dialog.editor.set_code("boom")
    dialog.run_button.click()
    assert dialog.status_label.text().startswith("Line 1: NameError")

    dialog.reset_button.click()
    assert not canvas.has_custom_code

    canvas.plot(sample_data(), "Scatter")
    assert dialog.editor.toPlainText() == canvas.code


def test_saved_script_runs_on_its_own(tmp_path):
    data = sample_data(y_errors=np.full(9, 0.1))
    result = FitResult(MODELS["Gaussian"], np.array([1, 2, 0.7]), np.ones(3), 1.0)
    code = generate_plot_code(data, STYLE, result) + "fig.savefig('out.png')\n"
    values = {name: getattr(APP_THEME, name) for name in APP_THEME.__dataclass_fields__}
    script = tmp_path / "plot.py"
    script.write_text(
        standalone_script(code, APP_THEME.rc(), values, data), encoding="utf-8"
    )

    subprocess.run(
        [sys.executable, str(script)],
        check=True,
        cwd=tmp_path,
        env={**os.environ, "MPLBACKEND": "agg"},
    )
    assert (tmp_path / "out.png").exists()
