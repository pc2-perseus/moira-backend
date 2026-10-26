from collections.abc import Sequence

from .base import ValidationService


class CompositeValidationService[T](ValidationService[T]):
    def __init__(self, validators: Sequence[ValidationService[T]]):
        self.validators = tuple(validators)

    def validate(self, value: T) -> None:
        for validator in self.validators:
            validator.validate(value=value)
