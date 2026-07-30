"""
core/exceptions.py

Application exception hierarchy.

All custom exceptions inherit from AppError so that a single
FastAPI exception handler can catch and format any application
error into a consistent JSON response.

More specific exception subclasses (e.g., DatabaseError, DhanAPIError)
will be added as those layers are introduced in later steps.
"""


class AppError(Exception):
    """Base exception for all application-level errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(AppError):
    """Raised when a requested resource does not exist."""

    def __init__(self, resource: str, identifier: str | int) -> None:
        super().__init__(
            message=f"{resource} '{identifier}' was not found.",
            status_code=404,
        )


class ValidationError(AppError):
    """Raised when a business-rule validation fails (distinct from Pydantic errors)."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=422)


class AuthenticationError(AppError):
    """Raised when credentials are missing, invalid, or a token has expired/is malformed — never distinguishes which, so a caller can't enumerate valid usernames via error messages."""

    def __init__(self, message: str = "Could not validate credentials.") -> None:
        super().__init__(message=message, status_code=401)


class AuthorizationError(AppError):
    """Raised when a caller is authenticated but not permitted to perform the requested action."""

    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(message=message, status_code=403)
