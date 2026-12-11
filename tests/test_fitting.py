import numpy as np
import pytest

from origin_uwr.core import MODELS, fit


@pytest.fixture
def rng():
    return np.random.default_rng(seed=0)


@pytest.mark.parametrize(
    ("model_name", "true_parameters"),
    [
        ("Linear", [2.0, -1.0]),
        ("Quadratic", [0.5, -2.0, 3.0]),
        ("Exponential", [1.5, 0.3]),
        ("Gaussian", [4.0, 5.0, 1.2]),
    ],
)
def test_fit_recovers_known_parameters(rng, model_name, true_parameters):
    model = MODELS[model_name]
    x = np.linspace(0, 10, 200)
    y = model.function(x, *true_parameters) + rng.normal(0, 0.01, x.size)

    result = fit(model, x, y)

    np.testing.assert_allclose(result.parameters, true_parameters, rtol=0.02)
    assert result.r_squared > 0.999
    assert np.all(result.errors < 0.05)


def test_perfect_line_has_r_squared_one():
    result = fit(MODELS["Linear"], [0, 1, 2, 3], [1, 3, 5, 7])

    assert result.r_squared == pytest.approx(1.0)
    assert result.evaluate([10]) == pytest.approx([21.0])


def test_too_few_points_raises():
    with pytest.raises(ValueError, match="at least 3"):
        fit(MODELS["Linear"], [1, 2], [3, 4])


def test_summary_contains_parameters():
    result = fit(MODELS["Linear"], [0, 1, 2, 3], [1, 3, 5, 7])
    text = result.summary()

    assert "a = 2" in text
    assert "b = 1" in text
    assert "R²" in text


def test_unweighted_fit_has_no_chi_squared():
    result = fit(MODELS["Linear"], [0, 1, 2, 3], [1, 3, 5, 7.1])

    assert not result.is_weighted
    assert result.reduced_chi_squared is None
    assert "χ²" not in result.summary()


def test_weighted_fit_gives_reduced_chi_squared_near_one(rng):
    sigma = 0.5
    x = np.linspace(0, 10, 400)
    y = 2.0 * x + 1.0 + rng.normal(0, sigma, x.size)

    result = fit(MODELS["Linear"], x, y, y_errors=np.full(x.size, sigma))

    assert result.is_weighted
    assert result.degrees_of_freedom == 398
    assert result.reduced_chi_squared == pytest.approx(1.0, abs=0.15)
    assert "χ²/ndf" in result.summary()


def test_parameter_errors_follow_given_uncertainties(rng):
    x = np.linspace(0, 10, 50)
    y = 2.0 * x + 1.0 + rng.normal(0, 0.1, x.size)

    small = fit(MODELS["Linear"], x, y, y_errors=np.full(x.size, 0.1))
    large = fit(MODELS["Linear"], x, y, y_errors=np.full(x.size, 1.0))

    np.testing.assert_allclose(large.errors, 10 * small.errors)
