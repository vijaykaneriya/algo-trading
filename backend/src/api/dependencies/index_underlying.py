"""
api/dependencies/index_underlying.py

FastAPI dependency provider for IndexUnderlyingRegistry — the static,
stateless catalog of supported index underlyings (Enterprise Instrument
Selection Framework). No I/O, no config, so this is the simplest
possible module-level singleton: one instance, no constructor
arguments, matching every other engine's shape without the DhanConfig/
Settings wiring the option-chain-touching providers need.
"""

from typing import Annotated

from fastapi import Depends

from src.services.index_underlying_registry import IndexUnderlyingRegistry

_registry = IndexUnderlyingRegistry()


def get_index_underlying_registry() -> IndexUnderlyingRegistry:
    return _registry


IndexUnderlyingRegistryDep = Annotated[IndexUnderlyingRegistry, Depends(get_index_underlying_registry)]
