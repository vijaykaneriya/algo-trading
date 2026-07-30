"""
domain/entities/user.py

User — the authenticated principal, and Role — the foundation
role/permission set (Step 15's explicit scope: a role foundation, not
business-specific permissions; matches the frontend's Role union
exactly so a JWT's `roles` claim needs no translation on either side).

User carries no password field — see infrastructure/database/models/user.py's
UserModel for where the hash actually lives. Nothing outside
AuthService/UserRepository ever constructs a UserModel or sees a hash;
every other layer works with this plain domain entity.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class Role(str, Enum):
    ADMINISTRATOR = "administrator"
    TRADER = "trader"
    RISK_MANAGER = "risk-manager"
    VIEWER = "viewer"


@dataclass(frozen=True, slots=True)
class User:
    """The authenticated user, stripped of anything storage-specific (hash, ORM relationship plumbing)."""

    id: str
    username: str
    email: str
    display_name: str
    roles: tuple[Role, ...]
    is_active: bool
    last_login_at: datetime | None
