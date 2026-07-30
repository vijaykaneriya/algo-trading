"""
core/logging.py

Configures Loguru as the application-wide logger.

Called once during application startup (inside the FastAPI lifespan handler).
Replaces the default Python `logging` module handler so that all libraries
that use standard logging are also captured by Loguru.
"""

import logging
import sys

from loguru import logger

from src.core.config import get_settings


class _InterceptHandler(logging.Handler):
    """
    Redirect standard library `logging` records into Loguru.

    This ensures uvicorn's internal access logs appear in the same
    formatted output as our own log statements.
    """

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level: str | int = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back  # type: ignore[assignment]
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


def setup_logging() -> None:
    """
    Configure Loguru for the entire application.

    - Development : human-readable, coloured output to stdout.
    - Production  : JSON-serialised output (pipe-friendly for log aggregators).
    """
    settings = get_settings()

    # Remove the default Loguru sink
    logger.remove()

    if settings.is_production:
        # Structured JSON — easy to ingest with CloudWatch, Loki, Datadog, etc.
        logger.add(sys.stdout, serialize=True, level="INFO")
    else:
        log_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> — "
            "<level>{message}</level>"
        )
        logger.add(sys.stdout, format=log_format, level="DEBUG", colorize=True)

    # Intercept standard library logging (uvicorn, sqlalchemy, etc.)
    logging.basicConfig(handlers=[_InterceptHandler()], level=0, force=True)

    # Bug fix: the `websockets` library's own DEBUG-level wire-trace logs
    # the full request line, including the Dhan access token that
    # MarketDataService.connect() (services/market_data_service.py) puts in
    # the query string — e.g. "GET /?version=2&token=eyJ...". Our own
    # logger.info() call there correctly omits it, but that library-level
    # DEBUG trace bypassed it entirely once intercepted by the handler
    # above. Raised to INFO here specifically (not touching the app's own
    # DEBUG verbosity for anything else, and not touching
    # MarketDataService, which is off-limits) — INFO still shows connect/
    # disconnect/error events from the library, just not the raw wire
    # frames that contain the token.
    logging.getLogger("websockets").setLevel(logging.INFO)

    logger.info(f"Logging initialised | env={settings.app_env}")
