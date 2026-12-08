"""Administrative and protected demonstration mode access guard."""

from __future__ import annotations

import hmac

from fastapi import Header, HTTPException, Request

from app.core.config import ADMIN_TOKEN, DEMO_READONLY


def is_admin_authorized(token_header: str | None) -> bool:
    """Return True if administrative mutations are permitted for the incoming request."""
    if ADMIN_TOKEN:
        if not token_header:
            return False
        candidate = token_header.removeprefix("Bearer ").strip()
        return hmac.compare_digest(candidate, ADMIN_TOKEN)
    return not DEMO_READONLY


def require_admin_access(
    request: Request,
    authorization: str | None = Header(default=None),
    x_bridge_admin_token: str | None = Header(default=None),
) -> None:
    """FastAPI dependency protecting mutating administrative endpoints."""
    supplied = x_bridge_admin_token or authorization
    if ADMIN_TOKEN:
        if not is_admin_authorized(supplied):
            raise HTTPException(
                status_code=401,
                detail="Admin token required for this operation. Supply X-Bridge-Admin-Token or Authorization Bearer token.",
            )
        return

    if DEMO_READONLY:
        raise HTTPException(
            status_code=403,
            detail=(
                "Protected demonstration mode is active on this deployment: "
                "read-only natural-language querying is enabled, while database uploads, "
                "schema switching, vocabulary edits, and settings changes are disabled unless BRIDGE_ADMIN_TOKEN is configured."
            ),
        )
