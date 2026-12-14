import json
from functools import lru_cache
from hmac import compare_digest

from fastapi import HTTPException

from app.core.config import settings


@lru_cache(maxsize=1)
def configured_tokens(raw: str) -> dict[str, str]:
    if not raw:
        return {}
    tokens = json.loads(raw)
    if (
        not isinstance(tokens, dict) or not tokens
        or any(not user or ':' in user or not isinstance(token, str) or len(token) < 32
               or not token.isascii() or not token.isalnum() for user, token in tokens.items())
        or len(set(tokens.values())) != len(tokens)
    ):
        raise ValueError("API_TOKENS must map user IDs to distinct alphanumeric tokens of at least 32 characters")
    return tokens


def authorize_session(user_id: str, authorization: str | None) -> None:
    tokens = configured_tokens(settings.API_TOKENS)
    if not tokens:
        return
    scheme, _, presented = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and presented.isascii() and presented:
        for owner, token in tokens.items():
            if compare_digest(presented, token):
                if owner != user_id:
                    raise HTTPException(403, "Session belongs to a different user")
                return
    raise HTTPException(401, "Valid bearer token required", headers={"WWW-Authenticate": "Bearer"})
