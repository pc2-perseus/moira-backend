class DomainError(Exception):
    """An application error translated into an HTTP response at the API boundary."""


class NotFoundError(DomainError):
    pass


class ForbiddenError(DomainError):
    pass


class UnauthorizedError(DomainError):
    pass


class InvalidOperationError(DomainError):
    pass


class ValidationError(DomainError):
    pass
