from __future__ import annotations

import logging

from aiohttp import web

from app.auth.jwt_utils import sign_jwt
from app.auth.tg_auth import validate_init_data

logger = logging.getLogger(__name__)


async def auth_handler(request: web.Request) -> web.Response:
    bot_token: str = request.app["bot_token"]
    jwt_secret: str = request.app["jwt_secret"]

    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)

    init_data = body.get("init_data", "")
    try:
        user = validate_init_data(init_data, bot_token)
    except ValueError as e:
        logger.warning("Auth failed: %s", e)
        return web.json_response({"error": str(e)}, status=401)

    token = sign_jwt(
        {
            "tg_id": user["id"],
            "first_name": user.get("first_name", ""),
            "username": user.get("username"),
        },
        jwt_secret,
    )
    return web.json_response({"token": token})


def create_auth_app(bot_token: str, jwt_secret: str) -> web.Application:
    app = web.Application()
    app["bot_token"] = bot_token
    app["jwt_secret"] = jwt_secret
    app.router.add_post("/auth", auth_handler)
    return app
