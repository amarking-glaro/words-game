from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import parse_qsl, unquote


def validate_init_data(init_data: str, bot_token: str) -> dict:
    """Проверяет подпись Telegram WebApp initData

    Возвращает dict с данными пользователя (id, first_name, username, ...)
    Выбрасывает ValueError, если подпись неверна или данные отсутствуют
    """
    params = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = params.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash in initData")

    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(params.items())
    )

    secret_key = hmac.new(
        b"WebAppData", bot_token.encode(), hashlib.sha256
    ).digest()
    expected_hash = hmac.new(
        secret_key, data_check_string.encode(), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(received_hash, expected_hash):
        raise ValueError("initData signature mismatch")

    user_str = params.get("user")
    if not user_str:
        raise ValueError("Missing user in initData")

    return json.loads(unquote(user_str))
