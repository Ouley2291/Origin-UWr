from dataclasses import dataclass


@dataclass(frozen=True)
class Uncertainty:
    column: int | None = None
    value: float | None = None


    @classmethod
    def from_column(cls, index):
        return cls(column=index)


    @classmethod
    def constant(cls, value):
        return cls(value=value)


    @property
    def is_set(self):
        return self.column is not None or self.value is not None
