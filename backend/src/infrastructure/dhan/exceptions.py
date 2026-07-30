"""
infrastructure/dhan/exceptions.py

Typed exception hierarchy for Dhan API errors.

All exceptions map directly to documented Dhan error shapes:
  {"errorType": "...", "errorCode": "...", "errorMessage": "..."}

Source: https://dhanhq.co/docs/v2/#errors
        https://dhanhq.co/docs/v2/annexure/#trading-api-error
"""


class DhanAPIError(Exception):
    """
    Base exception for all Dhan API errors.

    Wraps the three-field error body that Dhan returns on failure:
      errorType    — category of error (e.g. "Invalid_Request")
      errorCode    — Dhan error code (e.g. "DH-901", "DH-905")
      errorMessage — human-readable description
      http_status  — the HTTP status code of the response
    """

    def __init__(
        self,
        error_type: str,
        error_code: str,
        error_message: str,
        http_status: int,
    ) -> None:
        self.error_type = error_type
        self.error_code = error_code
        self.error_message = error_message
        self.http_status = http_status
        super().__init__(
            f"[{http_status}] Dhan {error_code} ({error_type}): {error_message}"
        )

    @classmethod
    def from_response_body(cls, body: dict, http_status: int) -> "DhanAPIError":
        """
        Factory — parse Dhan's standard error body into the correct subclass.

        Dhan error response shape:
            {"errorType": "...", "errorCode": "...", "errorMessage": "..."}
        """
        error_type = body.get("errorType", "Unknown")
        error_code = body.get("errorCode", "Unknown")
        error_message = body.get("errorMessage", "No message provided")

        # Map to specific subclasses based on HTTP status
        if http_status == 401:
            return DhanAuthError(error_type, error_code, error_message)
        if http_status == 429:
            return DhanRateLimitError(error_type, error_code, error_message)
        if http_status >= 500:
            return DhanServerError(error_type, error_code, error_message, http_status)

        return cls(error_type, error_code, error_message, http_status)


class DhanAuthError(DhanAPIError):
    """
    Raised when the access-token is missing, invalid, or expired (HTTP 401).

    Access tokens expire after 24 hours.
    Renew from: web.dhan.co → My Profile → Access DhanHQ APIs
    """

    def __init__(self, error_type: str, error_code: str, error_message: str) -> None:
        super().__init__(error_type, error_code, error_message, http_status=401)


class DhanRateLimitError(DhanAPIError):
    """
    Raised when the Dhan API rate limit is exceeded (HTTP 429).

    Note: Order modifications are capped at 25 per order.
    Source: https://dhanhq.co/docs/v2/#rate-limit
    """

    def __init__(self, error_type: str, error_code: str, error_message: str) -> None:
        super().__init__(error_type, error_code, error_message, http_status=429)


class DhanServerError(DhanAPIError):
    """Raised when Dhan returns a 5xx server-side error."""

    def __init__(
        self,
        error_type: str,
        error_code: str,
        error_message: str,
        http_status: int,
    ) -> None:
        super().__init__(error_type, error_code, error_message, http_status)


class DhanNetworkError(Exception):
    """
    Raised when the HTTP call to Dhan fails at the network level.

    Covers connection timeouts, DNS failures, and other transport-level
    issues — i.e. errors that occur *before* a response is received.
    """

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(f"Dhan network error: {message}")
