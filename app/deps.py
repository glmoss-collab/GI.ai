"""
Auth gate. The launch decision (Cloudflare Access vs Firebase Auth) is a config
switch here, not a rewrite — flip AUTH_MODE when you're ready.

  dev        -> no auth, local only. Logs a loud warning on every call.
  cloudflare -> trust the identity Cloudflare Access already verified upstream.
                ONLY safe if the Cloud Run origin is locked so nothing can reach
                it except Cloudflare.
  firebase   -> verify a Firebase ID token; tenant comes from a custom claim.
"""

import logging

from fastapi import Header, HTTPException

from .config import settings

log = logging.getLogger("estimate-api.auth")


async def current_user(
    authorization: str | None = Header(default=None),
    cf_access_authenticated_user_email: str | None = Header(default=None),
) -> dict:
    mode = settings.auth_mode

    if mode == "dev":
        log.warning("AUTH_MODE=dev — request is UNAUTHENTICATED. Do not use in prod.")
        return {"email": "dev@local", "tenant": "gi"}

    if mode == "cloudflare":
        if not cf_access_authenticated_user_email:
            raise HTTPException(status_code=401, detail="Missing Cloudflare Access identity")
        return {"email": cf_access_authenticated_user_email, "tenant": "gi"}

    if mode == "firebase":
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(status_code=401, detail="Missing bearer token")
        token = authorization.split(" ", 1)[1]
        try:
            from firebase_admin import auth as fb_auth  # imported lazily
            claims = fb_auth.verify_id_token(token)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=401, detail="Invalid token") from exc
        return {"email": claims.get("email", ""), "tenant": claims.get("tenant", "")}

    raise HTTPException(status_code=500, detail=f"Unknown AUTH_MODE={mode!r}")
