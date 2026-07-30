"""
main.py

Application entry point.

Usage:
    # Development (auto-reload on file changes)
    uvicorn main:app --reload

    # Or run this file directly
    python main.py

The `app` object is also imported by uvicorn when deployed with:
    uvicorn main:app --host 0.0.0.0 --port 8000
"""

import uvicorn

from src.api.app import create_app
from src.core.config import get_settings

# Build the application — used both when importing (uvicorn) and running directly
app = create_app()

if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run(
        "main:app",
        host=settings.app_host,
        port=settings.app_port,
        reload=settings.app_debug,
        log_level="debug" if settings.app_debug else "info",
    )
