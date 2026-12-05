"""The app's versioned API surface: every route under ``v1`` requires a gateway caller token.

The loader fails closed — a route module reached with no declaring ancestor raises — so the access
rule lives here, not per module. The gateway's token middleware binds the caller token to the
request; a request without one is refused with 401, per RFC 7235.
"""

from fastapi import HTTPException, params, status
from mistralai_capabilities.apps.tokens import current_token


def _caller_token_requis() -> None:
    if not current_token():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise.",
            headers={"WWW-Authenticate": "Bearer"},
        )


dependencies: tuple[params.Depends, ...] = (params.Depends(_caller_token_requis),)
