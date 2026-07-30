#!/usr/bin/env python3
"""
scripts/create_user.py

Creates a user directly in the database. There is no registration API
(out of scope for Step 15 — matches the frontend's login page, which
has no registration screen either) — this script is the only way a
user account gets created today.

Usage:
    python scripts/create_user.py --username jdoe --email jdoe@example.com \
        --display-name "Jane Doe" --role trader --role risk-manager

    # Omit --password to be prompted (not echoed) instead of passing it
    # as a plaintext CLI argument that would sit in shell history.
    python scripts/create_user.py --username admin --email admin@example.com \
        --display-name Administrator --role administrator
"""

import argparse
import asyncio
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.core.config import get_settings  # noqa: E402
from src.domain.entities.user import Role  # noqa: E402
from src.infrastructure.database.engine import create_engine, create_session_factory  # noqa: E402
from src.services.auth_service import AuthService  # noqa: E402


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--username", required=True)
    parser.add_argument("--email", required=True)
    parser.add_argument("--display-name", required=True)
    parser.add_argument("--password", help="Prompted for (hidden input) if omitted.")
    parser.add_argument(
        "--role",
        action="append",
        dest="roles",
        choices=[role.value for role in Role],
        help="Repeatable. Defaults to 'viewer' if none given.",
    )
    return parser.parse_args()


async def main() -> None:
    args = _parse_args()
    password = args.password or getpass.getpass("Password: ")
    if not args.password and password != getpass.getpass("Confirm password: "):
        print("Passwords did not match.", file=sys.stderr)
        raise SystemExit(1)

    roles = tuple(Role(r) for r in args.roles) if args.roles else (Role.VIEWER,)

    settings = get_settings()
    engine = create_engine(settings.database_url, echo=False, pool_size=1, max_overflow=0)
    session_factory = create_session_factory(engine)
    auth_service = AuthService(
        session_factory,
        jwt_secret_key=settings.jwt_secret_key,
        jwt_algorithm=settings.jwt_algorithm,
        jwt_access_token_expire_minutes=settings.jwt_access_token_expire_minutes,
    )

    try:
        user = await auth_service.create_user(
            username=args.username,
            email=args.email,
            password=password,
            display_name=args.display_name,
            roles=roles,
        )
    finally:
        await engine.dispose()

    print(f"Created user '{user.username}' ({user.id}) with roles: {', '.join(r.value for r in user.roles)}")


if __name__ == "__main__":
    asyncio.run(main())
