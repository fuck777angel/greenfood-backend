from __future__ import annotations

from flask import current_app
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="greenfood-api")


def issue_client_token(client_id: int) -> str:
    return _serializer().dumps({"client_id": client_id})


def resolve_client_token(token: str, max_age_seconds: int = 60 * 60 * 24 * 30) -> int | None:
    try:
        payload = _serializer().loads(token, max_age=max_age_seconds)
    except (BadSignature, SignatureExpired):
        return None
    return payload.get("client_id")

