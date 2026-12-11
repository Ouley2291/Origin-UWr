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
    initial_guess: Callable | None = None


MODELS = {
    model.name: model
    for model in (
        FitModel("Linear", "a·x + b", linear, ("a", "b")),
        FitModel("Quadratic", "a·x² + b·x + c", quadratic, ("a", "b", "c")),
        FitModel(
            "Exponential", "a·exp(b·x)", exponential, ("a", "b"), guess_exponential
        ),
        FitModel(
            "Gaussian",
            "a·exp(-(x - μ)² / 2σ²)",
            gaussian,
            ("a", "μ", "σ"),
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


    def summary(self):
        weighting = "weighted by Y errors" if self.is_weighted else "unweighted"
        lines = [f"{self.model.name} ({weighting}):  y = {self.model.formula}"]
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


def fit(model, x, y, y_errors=None):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    sigma = None if y_errors is None else np.asarray(y_errors, dtype=float)
    parameter_count = len(model.parameter_names)

    if len(x) <= parameter_count:
        raise ValueError(
            f"{model.name} fit needs at least {parameter_count + 1} points"
        )

    initial = model.initial_guess(x, y) if model.initial_guess else None

    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore", OptimizeWarning)
        try:
            parameters, covariance = curve_fit(
                model.function,
                x,
                y,
                p0=initial,
                sigma=sigma,
                absolute_sigma=sigma is not None,
                maxfev=10_000,
            )
        except RuntimeError as error:
            raise ValueError(f"{model.name} fit did not converge") from error

    errors = np.sqrt(np.abs(np.diag(covariance)))
    predicted = model.function(x, *parameters)

    return FitResult(
        model=model,
        parameters=parameters,
        errors=errors,
        r_squared=r_squared(y, predicted),
        chi_squared=chi_squared(y, predicted, sigma),
        degrees_of_freedom=len(x) - parameter_count,
    )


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
