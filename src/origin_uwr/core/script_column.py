import operator

import numpy as np
from numpy.lib.mixins import NDArrayOperatorsMixin

from .formulas import is_column_name

MAX_LENGTH = 1_000_000


class ScriptColumn(NDArrayOperatorsMixin):
    def __init__(self, values=()):
        self._values = np.array(values, dtype=float)


    def __array__(self, dtype=None, copy=None):
        if copy is False:
            return np.asarray(self._values, dtype=dtype)
        return np.array(self._values, dtype=dtype)


    def __array_ufunc__(self, ufunc, method, *inputs, out=None, **options):
        length = max(
            [len(value) for value in inputs if isinstance(value, ScriptColumn)],
            default=0,
        )
        arrays = [
            value.padded(length) if isinstance(value, ScriptColumn) else value
            for value in inputs
        ]
        result = getattr(ufunc, method)(*arrays, **options)

        if out is not None:
            return self.store_result(out[0], result)
        if isinstance(result, np.ndarray) and result.ndim == 1 and is_float(result):
            return ScriptColumn(result)
        return result


    @staticmethod
    def store_result(target, result):
        if isinstance(target, ScriptColumn):
            target._values = np.array(result, dtype=float)
        else:
            target[...] = result
        return target


    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        return getattr(self._values, name)


    def __len__(self):
        return len(self._values)


    def __iter__(self):
        return iter(self._values.copy())


    def __contains__(self, value):
        return value in self._values


    def __bool__(self):
        return bool(self._values)


    def __repr__(self):
        return repr(self._values)


    def __getitem__(self, index):
        index = plain_index(index)
        if is_row(index) and index >= len(self):
            return np.float64(np.nan)
        if is_mask(index):
            return self.padded(len(index))[padded_mask(index, len(self))]
        result = self._values[index]
        return result.copy() if isinstance(result, np.ndarray) else result


    def __setitem__(self, index, value):
        index = plain_index(index)
        self.grow(needed_length(index, value))
        if is_mask(index):
            index = padded_mask(index, len(self))
        self._values[index] = value


    def grow(self, length):
        if length > MAX_LENGTH:
            raise IndexError(f"Row {length - 1} is too far, the limit is {MAX_LENGTH}")
        self._values = self.padded(length)


    def padded(self, length):
        missing = length - len(self)
        if missing <= 0:
            return self._values
        return np.append(self._values, np.full(missing, np.nan))


class ScriptVariables(dict):
    def __setitem__(self, name, value):
        if is_column_name(name) and is_number_array(value):
            value = ScriptColumn(value)
        super().__setitem__(name, value)


def is_number_array(value):
    return isinstance(value, np.ndarray) and value.ndim == 1 and value.dtype.kind in "iuf"


def is_float(values):
    return values.dtype.kind == "f"


def plain_index(index):
    if isinstance(index, (slice, tuple)) or index is Ellipsis or index is None:
        return index
    if isinstance(index, (list, np.ndarray)):
        return np.asarray(index) if len(index) else np.array([], dtype=int)
    return operator.index(index)


def is_row(index):
    return isinstance(index, int)


def is_mask(index):
    return isinstance(index, np.ndarray) and index.dtype == bool


def padded_mask(mask, length):
    return np.append(mask, np.zeros(max(length - len(mask), 0), dtype=bool))


def needed_length(index, value):
    if is_row(index):
        return index + 1
    if is_mask(index):
        return len(index)
    if isinstance(index, np.ndarray):
        return int(index.max()) + 1 if index.size else 0
    if isinstance(index, slice):
        return slice_length(index, value)
    return 0


def slice_length(index, value):
    if index.stop is not None:
        return operator.index(index.stop)
    start = index.start or 0
    if start >= 0 and index.step in (None, 1) and np.ndim(value) == 1:
        return start + len(value)
    return 0
