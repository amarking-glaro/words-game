from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

_HEADER = (
    base64.urlsafe_b64encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode()
    )
    .rstrip(b"=")
    .decode()
)


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _b64url_decode(s: str) -> bytes:
    padding = 4 - len(s) % 4
    return base64.urlsafe_b64decode(s + "=" * padding)


def sign_jwt(payload: dict, secret: str, ttl: int = 86400) -> str:
    """Создаёт подписанный HS256 JWT с полем exp"""
    body = _b64url_encode(
        json.dumps(
            {**payload, "exp": int(time.time()) + ttl}, separators=(",", ":")
        ).encode()
    )
    msg = f"{_HEADER}.{body}"
    sig = _b64url_encode(
        hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()
    )
    return f"{msg}.{sig}"


def verify_jwt(token: str, secret: str) -> dict:
    """Проверяет подпись и срок действия JWT. Возвращает payload"""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format")
    header, body, sig = parts
    msg = f"{header}.{body}"
    expected = _b64url_encode(
        hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()
    )
    if not hmac.compare_digest(sig, expected):
        raise ValueError("Invalid signature")
    payload = json.loads(_b64url_decode(body))
    if payload.get("exp", 0) < time.time():
        raise ValueError("Token expired")
    return payload
