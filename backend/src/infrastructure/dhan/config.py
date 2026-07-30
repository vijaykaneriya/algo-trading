"""
infrastructure/dhan/config.py

Dhan-specific configuration container.

Why a separate dataclass instead of using Settings directly?
  - The infrastructure layer should not import from core/config
    (that would couple it upward through the dependency chain).
  - This dataclass is constructed once from Settings in the DI layer
    and passed into DhanHttpClient — making the client independently
    testable with any config values without touching environment variables.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DhanConfig:
    """
    Immutable configuration for the Dhan HTTP client.

    Attributes:
        client_id    : Your Dhan client ID (acts as identity on each request).
        access_token : 24-hour JWT token from web.dhan.co.
        base_url     : Root URL for all Dhan API v2 endpoints.
        timeout      : HTTP request timeout in seconds.
    """

    client_id: str
    access_token: str
    base_url: str
    timeout: float = 30.0

    @property
    def auth_headers(self) -> dict[str, str]:
        """
        Returns every header needed across Dhan's v2 API.

        Confirmed from official docs:
          - 'access-token' : JWT access token
          - 'dhanClientId' : Your client / account ID — used by most v2
            endpoints (profile, orders, positions, funds, historical data, ...)
          - 'client-id'    : the SAME client ID, but under a different header
            name — the Option Chain endpoints (POST /optionchain,
            POST /optionchain/expirylist) specifically require this one
            instead of 'dhanClientId' and reject the request with
            "ClientId is invalid" (error 810) if it's missing, even though
            'dhanClientId' is also present. This was discovered by
            comparing a real 401 response body against Dhan's own docs
            (Step 10.5) — not a guess. Sending both on every request is
            harmless for endpoints that only look for one of them.
        Source: https://dhanhq.co/docs/v2/#structure
                https://dhanhq.co/docs/v2/option-chain/
        """
        return {
            "access-token": self.access_token,
            "dhanClientId": self.client_id,
            "client-id": self.client_id,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
