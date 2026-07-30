"""
infrastructure/dhan/client.py

Async HTTP client for the Dhan API.

Responsibilities:
  - Attach authentication headers (access-token, dhanClientId) to every request.
  - Parse Dhan's standard error response body into typed exceptions.
  - Manage the httpx.AsyncClient lifecycle (open on startup, close on shutdown).
  - Provide low-level get() / post() / put() / delete() primitives.

This class knows NOTHING about business logic — it only knows how to make
HTTP calls to Dhan and report errors. Business meaning lives in DhanService.
"""

from typing import Any

import httpx
from loguru import logger

from src.infrastructure.dhan.config import DhanConfig
from src.infrastructure.dhan.exceptions import (
    DhanAPIError,
    DhanNetworkError,
)


class DhanHttpClient:
    """
    Async HTTP client for Dhan API v2.

    Usage (managed via lifespan — see api/app.py):
        client = DhanHttpClient(config)
        await client.start()
        ...
        await client.stop()

    All requests automatically include:
        - access-token header
        - dhanClientId header
        - Content-Type: application/json
        - Accept: application/json
    """

    def __init__(self, config: DhanConfig) -> None:
        self._config = config
        self._client: httpx.AsyncClient | None = None

    async def start(self) -> None:
        """
        Create and open the underlying httpx.AsyncClient.
        Must be called once before any requests are made.
        Called from the FastAPI lifespan startup hook.
        """
        self._client = httpx.AsyncClient(
            base_url=self._config.base_url,
            headers=self._config.auth_headers,
            timeout=httpx.Timeout(self._config.timeout),
        )
        logger.info(
            f"DhanHttpClient initialised | base_url={self._config.base_url} "
            f"| timeout={self._config.timeout}s"
        )

    async def stop(self) -> None:
        """
        Gracefully close the httpx client and release connections.
        Called from the FastAPI lifespan shutdown hook.
        """
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            logger.info("DhanHttpClient closed")

    # ── Internal helpers ──────────────────────────────────────────

    @property
    def _http(self) -> httpx.AsyncClient:
        """Guard — raises if the client was not started."""
        if self._client is None:
            raise RuntimeError(
                "DhanHttpClient is not initialised. "
                "Ensure start() is called during application startup."
            )
        return self._client

    async def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        """
        Validate the HTTP response and return its JSON body.

        Raises a typed DhanAPIError subclass on any non-2xx status code,
        parsing Dhan's standard error body:
            {"errorType": "...", "errorCode": "...", "errorMessage": "..."}
        """
        logger.debug(
            f"Dhan response | {response.request.method} {response.request.url} "
            f"→ HTTP {response.status_code}"
        )

        if response.is_success:
            # Some Dhan endpoints return 200 with an empty body
            if not response.content:
                return {}
            return response.json()

        # Parse error body — Dhan always returns JSON on errors
        try:
            error_body: dict = response.json()
        except Exception:
            error_body = {
                "errorType": "ParseError",
                "errorCode": "Unknown",
                "errorMessage": response.text or "Empty error response",
            }

        logger.warning(
            f"Dhan API error | HTTP {response.status_code} | "
            f"code={error_body.get('errorCode')} | "
            f"message={error_body.get('errorMessage')}"
        )

        raise DhanAPIError.from_response_body(error_body, response.status_code)

    # ── Public request methods ────────────────────────────────────

    async def get(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send a GET request to the given Dhan API path."""
        logger.debug(f"Dhan GET {path} | params={params}")
        try:
            response = await self._http.get(path, params=params)
        except httpx.TimeoutException as exc:
            raise DhanNetworkError(f"Request timed out: {path}") from exc
        except httpx.RequestError as exc:
            raise DhanNetworkError(f"Connection error: {exc}") from exc

        return await self._handle_response(response)

    async def post(
        self,
        path: str,
        *,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send a POST request with a JSON body to the given Dhan API path."""
        logger.debug(f"Dhan POST {path}")
        try:
            response = await self._http.post(path, json=body or {})
        except httpx.TimeoutException as exc:
            raise DhanNetworkError(f"Request timed out: {path}") from exc
        except httpx.RequestError as exc:
            raise DhanNetworkError(f"Connection error: {exc}") from exc

        return await self._handle_response(response)

    async def put(
        self,
        path: str,
        *,
        body: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send a PUT request with a JSON body to the given Dhan API path."""
        logger.debug(f"Dhan PUT {path}")
        try:
            response = await self._http.put(path, json=body or {})
        except httpx.TimeoutException as exc:
            raise DhanNetworkError(f"Request timed out: {path}") from exc
        except httpx.RequestError as exc:
            raise DhanNetworkError(f"Connection error: {exc}") from exc

        return await self._handle_response(response)

    async def delete(
        self,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Send a DELETE request to the given Dhan API path."""
        logger.debug(f"Dhan DELETE {path}")
        try:
            response = await self._http.delete(path, params=params)
        except httpx.TimeoutException as exc:
            raise DhanNetworkError(f"Request timed out: {path}") from exc
        except httpx.RequestError as exc:
            raise DhanNetworkError(f"Connection error: {exc}") from exc

        return await self._handle_response(response)
