"""
api/dependencies/dhan.py

FastAPI dependency providers for Dhan infrastructure.

Why dependency injection instead of a module-level singleton?
  - FastAPI's DI system makes it trivial to override dependencies in tests
    by calling app.dependency_overrides[get_dhan_service] = mock_factory.
  - The client lifecycle is managed in lifespan (app.py), and these
    functions simply retrieve the already-initialised objects from app state.
"""

from typing import Annotated

from fastapi import Depends, Request

from src.infrastructure.dhan.client import DhanHttpClient
from src.services.dhan_service import DhanService


def get_dhan_client(request: Request) -> DhanHttpClient:
    """
    Retrieve the DhanHttpClient from application state.

    The client is stored on `app.state.dhan_client` during lifespan startup
    and removed on shutdown. Any router that needs the raw client can
    inject this — though normally routers should prefer `get_dhan_service`.
    """
    return request.app.state.dhan_client  # type: ignore[no-any-return]


def get_dhan_service(
    client: Annotated[DhanHttpClient, Depends(get_dhan_client)],
) -> DhanService:
    """
    Construct a DhanService with the current request's HTTP client.

    Usage in a router:
        @router.get("/example")
        async def example(service: DhanServiceDep) -> ...:
            data = await service._get("/some-path")
    """
    return DhanService(client)


# Typed aliases — used as type hints in router function signatures.
# This removes boilerplate: instead of Annotated[DhanService, Depends(get_dhan_service)]
# routers just write: service: DhanServiceDep
DhanServiceDep = Annotated[DhanService, Depends(get_dhan_service)]
