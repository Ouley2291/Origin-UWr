import numpy as np
import pytest

from origin_uwr.core import (
    Dataset,
    custom_model,
    find_model,
    fit,
    generate_plot_code,
    run_plot_code,
)
from origin_uwr.ui.plot_themes import APP_THEME


@pytest.mark.parametrize(
    ("formula", "parameters", "x"),
    [
        ("y = a * exp(-x / t) + c", [5, 2, 1], np.linspace(0, 10, 40)),
        ("a * np.exp(-x / t) + c", [5, 2e-6, 1], np.linspace(0, 1e-5, 40)),
        ("a * np.exp(-x / t) + c", [5, 800, 1], np.linspace(0, 4000, 40)),
        ("A * sin(w * x + p) + c", [3, 4.2, 1, 10], np.linspace(0, 10, 40)),
        ("a / (1 + exp(-(x - x0) / s))", [1e-6, 5, 0.4], np.linspace(0, 10, 40)),
        ("V * x / (K + x)", [200, 1.5], np.linspace(0, 10, 40)),
        ("a * x**n", [2, 1.7], np.linspace(1, 10, 40)),
    ],
)
def test_finds_parameters_without_start_values(formula, parameters, x):
    model = custom_model(formula)
    result = fit(model, x, model.function(x, *parameters))
    np.testing.assert_allclose(result.parameters, parameters, rtol=1e-3)


def test_parameters_keep_order_and_name_is_stable():
    model = custom_model("y = b*x + a")
    assert model.parameter_names == ("b", "a")
    assert model.name == "b * x + a"
    assert custom_model(model.name).name == model.name
    assert find_model("Linear").name == "Linear"


@pytest.mark.parametrize(
    ("formula", "message"),
    [
        ("", "Write a model"),
        ("a * (", "not a valid model"),
        ("a * x^2", r"\*\* for powers"),
        ("Magic", "Unknown model"),
        ("2 * x", "needs parameters"),
        ("y * x + a", "cannot use y"),
        ("a * math.exp(x * b)", "np instead of math"),
    ],
)
def test_helpful_errors(formula, message):
    with pytest.raises(ValueError, match=message):
        fit(custom_model(formula), np.arange(5), np.arange(5))


def test_generated_code_survives_difficult_names():
    rows = [[str(x), str(3 * x**2 + 2)] for x in range(10)]
    dataset = Dataset(["", ""], rows)
    data = dataset.plot_data(0, 1)
    points = dataset.xy_data(0, 1)
    model = custom_model("A * x**2 + valid")
    result = fit(model, points.x, points.y, x_range=(2, None))

    from matplotlib.figure import Figure

    figure = Figure()
    code = generate_plot_code(data, {"marker": "o"}, {0: result}, residuals=True)
    variables = run_plot_code(
        code, figure, figure.add_subplot(), APP_THEME, data.columns
    )
    np.testing.assert_allclose(
        variables["y_fit"], 3 * variables["x_fit"] ** 2 + 2, rtol=1e-6
    )
    assert variables["x_fit"][0] == 2
    residual_points = variables["ax_residuals"].lines[-1]
    assert len(residual_points.get_xdata()) == 8
    np.testing.assert_allclose(residual_points.get_ydata(), 0, atol=1e-6)


def test_range_limits_points():
    x = np.arange(10.0)
    y = np.where(x < 5, 2 * x + 1, 100)
    result = fit(find_model("Linear"), x, y, x_range=(None, 4))
    np.testing.assert_allclose(result.parameters, [2, 1], atol=1e-6)
    assert "only x ≤ 4" in result.summary()
    with pytest.raises(ValueError, match="in the selected range"):
        fit(find_model("Linear"), x, y, x_range=(0, 1))
