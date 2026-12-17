import warnings
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import OptimizeWarning, curve_fit


def linear(x, a, b):
    return a * x + b


def quadratic(x, a, b, c):
    return a * x**2 + b * x + c


def exponential(x, a, b):
    return a * np.exp(b * x)


def gaussian(x, a, mu, sigma):
    return a * np.exp(-((x - mu) ** 2) / (2 * sigma**2))


def guess_exponential(x, y):
    if np.all(y > 0):
        b, ln_a = np.polyfit(x, np.log(y), 1)
        return [np.exp(ln_a), b]
    if np.all(y < 0):
        b, ln_a = np.polyfit(x, np.log(-y), 1)
        return [-np.exp(ln_a), b]
    return [1.0, 0.0]


def guess_gaussian(x, y):
    peak = np.argmax(y)
    width = (x.max() - x.min()) / 4 or 1.0
    return [y[peak], x[peak], width]


@dataclass(frozen=True)
class FitModel:
    name: str
    formula: str
    function: Callable
    parameter_names: tuple[str, ...]
    expression: str
    initial_guess: Callable | None = None
    variables: tuple[str, ...] = ()


    @property
    def code_names(self):
        return self.variables or self.parameter_names


MODELS = {
    model.name: model
    for model in (
        FitModel("Linear", "a·x + b", linear, ("a", "b"), "a * x_fit + b"),
        FitModel(
            "Quadratic",
            "a·x² + b·x + c",
            quadratic,
            ("a", "b", "c"),
            "a * x_fit**2 + b * x_fit + c",
        ),
        FitModel(
            "Exponential",
            "a·exp(b·x)",
            exponential,
            ("a", "b"),
            "a * np.exp(b * x_fit)",
            guess_exponential,
        ),
        FitModel(
            "Gaussian",
            "a·exp(-(x - μ)² / 2σ²)",
            gaussian,
            ("a", "μ", "σ"),
            "a * np.exp(-((x_fit - μ) ** 2) / (2 * σ**2))",
            guess_gaussian,
        ),
    )
}


@dataclass
class FitResult:
    model: FitModel
    parameters: np.ndarray
    errors: np.ndarray
    r_squared: float
    chi_squared: float | None = None
    degrees_of_freedom: int = 0
    weighting: str = "unweighted"
    x_range: tuple[float | None, float | None] | None = None


    @property
    def is_weighted(self):
        return self.chi_squared is not None


    @property
    def reduced_chi_squared(self):
        if not self.is_weighted or self.degrees_of_freedom == 0:
            return None
        return self.chi_squared / self.degrees_of_freedom


    def evaluate(self, x):
        return self.model.function(np.asarray(x, dtype=float), *self.parameters)


    def title(self):
        if self.model.name == self.model.formula:
            return f"y = {self.model.formula}"
        return f"{self.model.name}:  y = {self.model.formula}"


    def summary(self):
        lines = [self.title(), f"({self.weighting})"]
        if self.x_range is not None:
            lines.append(describe_range(self.x_range))
        for name, value, error in zip(
            self.model.parameter_names, self.parameters, self.errors, strict=True
        ):
            lines.append(f"{name} = {value:.6g} ± {error:.2g}")
        lines.append(f"R² = {self.r_squared:.6f}")
        if self.reduced_chi_squared is not None:
            lines.append(
                f"χ²/ndf = {self.chi_squared:.4g} / {self.degrees_of_freedom}"
                f" = {self.reduced_chi_squared:.4g}"
            )
        return "\n".join(lines)


@dataclass
class PlotFit:
    result: FitResult
    columns: dict[str, np.ndarray]


EFFECTIVE_VARIANCE_ITERATIONS = 5


def describe_range(x_range):
    low, high = x_range
    if low is None:
        return f"only x ≤ {high:g}"
    if high is None:
        return f"only x ≥ {low:g}"
    return f"only {low:g} ≤ x ≤ {high:g}"


def range_mask(x, x_range):
    low, high = x_range or (None, None)
    mask = np.ones(len(x), dtype=bool)
    if low is not None:
        mask &= x >= low
    if high is not None:
        mask &= x <= high
    return mask


def fit(model, x, y, y_errors=None, x_errors=None, x_range=None):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    sigma_y = as_array_or_none(y_errors)
    sigma_x = as_array_or_none(x_errors)
    parameter_count = len(model.parameter_names)

    if x_range is not None:
        mask = range_mask(x, x_range)
        x, y = x[mask], y[mask]
        sigma_x = None if sigma_x is None else sigma_x[mask]
        sigma_y = None if sigma_y is None else sigma_y[mask]

    if len(x) <= parameter_count:
        raise ValueError(
            f"{model.name} fit needs at least {parameter_count + 1} points"
            f"{'' if x_range is None else ' in the selected range'}"
        )

    initial = model.initial_guess(x, y) if model.initial_guess else None

    if sigma_x is None:
        parameters, covariance = run_curve_fit(
            model.name, model.function, x, y, initial, sigma_y
        )
        sigma = sigma_y
    else:
        parameters, covariance, sigma = effective_variance_fit(
            model, x, y, initial, sigma_x, sigma_y
        )

    errors = np.sqrt(np.abs(np.diag(covariance)))
    predicted = model.function(x, *parameters)
    if not np.all(np.isfinite(predicted)):
        raise ValueError(f"{model.name} fit did not converge")

    return FitResult(
        model=model,
        parameters=parameters,
        errors=errors,
        r_squared=r_squared(y, predicted),
        chi_squared=chi_squared(y, predicted, sigma),
        degrees_of_freedom=len(x) - parameter_count,
        weighting=describe_weighting(sigma_x, sigma_y),
        x_range=x_range,
    )


def as_array_or_none(values):
    return None if values is None else np.asarray(values, dtype=float)


def run_curve_fit(name, function, x, y, initial, sigma):
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", OptimizeWarning)
        try:
            return curve_fit(
                function,
                x,
                y,
                p0=initial,
                sigma=sigma,
                absolute_sigma=sigma is not None,
                maxfev=10_000,
            )
        except RuntimeError as error:
            raise ValueError(f"{name} fit did not converge") from error


def effective_variance_fit(model, x, y, initial, sigma_x, sigma_y):
    parameters, covariance = run_curve_fit(
        model.name, model.function, x, y, initial, sigma_y
    )

    for _ in range(EFFECTIVE_VARIANCE_ITERATIONS):
        sigma = effective_sigma(model, x, parameters, sigma_x, sigma_y)
        parameters, covariance = run_curve_fit(
            model.name, model.function, x, y, parameters, sigma
        )

    return parameters, covariance, sigma


def effective_sigma(model, x, parameters, sigma_x, sigma_y):
    slope = derivative(model.function, x, parameters)
    variance = (slope * sigma_x) ** 2
    if sigma_y is not None:
        variance = variance + sigma_y**2
    sigma = np.sqrt(variance)

    positive = sigma[sigma > 0]
    if positive.size == 0:
        raise ValueError(
            "X uncertainties have no effect on a flat curve, add Y uncertainties"
        )
    return np.maximum(sigma, positive.min() * 1e-3)


def derivative(function, x, parameters):
    step = 1e-6 * np.maximum(np.abs(x), 1.0)
    with np.errstate(all="ignore"):
        forward = function(x + step, *parameters)
        backward = function(x - step, *parameters)
    return (forward - backward) / (2 * step)


def describe_weighting(sigma_x, sigma_y):
    if sigma_x is not None and sigma_y is not None:
        return "weighted by X and Y errors, effective variance"
    if sigma_x is not None:
        return "weighted by X errors, effective variance"
    if sigma_y is not None:
        return "weighted by Y errors"
    return "unweighted"


def chi_squared(y, predicted, sigma):
    if sigma is None:
        return None
    return float(np.sum(((y - predicted) / sigma) ** 2))


def r_squared(y, predicted):
    residual = np.sum((y - predicted) ** 2)
    total = np.sum((y - np.mean(y)) ** 2)
    if total == 0:
        return 1.0 if residual == 0 else 0.0
    return 1 - residual / total
