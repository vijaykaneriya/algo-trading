"""
api/v1/schemas/broker_live.py

Pydantic v2 schemas for the /broker/live/* DhanBroker diagnostic API.
"""

from pydantic import BaseModel


class LiveStatusResponse(BaseModel):
    connected: bool
    dry_run: bool
    emergency_stop: bool
    open_local_positions: int


class LiveConnectResponse(BaseModel):
    connected: bool
    dhan_client_id: str
    token_validity: str
    dry_run: bool
