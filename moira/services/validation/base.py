from abc import ABC, abstractmethod


class ValidationService[T](ABC):
    @abstractmethod
    def validate(self, value: T) -> None:
        """Validate a value, raising ValidationError when a rule fails."""
