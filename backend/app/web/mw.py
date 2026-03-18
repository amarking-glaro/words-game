import json
import typing

import aiohttp.web
from aiohttp.web_exceptions import HTTPException, HTTPUnprocessableEntity
from aiohttp.web_middlewares import middleware
from aiohttp_apispec import validation_middleware
from aiohttp_session import get_session

from app.store.database.models import AdminModel
from app.web.utils import error_json_response

if typing.TYPE_CHECKING:
    from app.web.app import Application, Request


HTTP_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "not_implemented",
    409: "conflict",
    500: "internal_server_error",
}


@middleware
async def auth_middleware(request: "Request", handler: typing.Callable):
    session = await get_session(request)
    if session:
        request.admin = AdminModel.from_session(session)
    else:
        request.admin = None
    return await handler(request)


@middleware
async def error_handling_middleware(request: "Request", handler):
    try:
        response = await handler(request)
    except HTTPUnprocessableEntity as e:
        return error_json_response(
            http_status=400,
            status=HTTP_ERROR_CODES[400],
            message=e.reason,
            data=json.loads(e.text),
        )
    except HTTPException as e:
        return error_json_response(
            http_status=e.status,
            status=HTTP_ERROR_CODES[e.status],
            message=str(e),
        )
    except Exception as e:
        request.app.logger.error("Exception", exc_info=e)
        return error_json_response(
            http_status=500, status="internal server error", message=str(e)
        )

    return response

@middleware
async def cors_middleware(request: "Request", handler: typing.Callable):
    origin = request.headers.get("Origin", "")
    allowed = set(
        request.app.config.cors.allowed_origins
        if request.app.config and request.app.config.cors
        else []
    )

    if origin and origin not in allowed:
        if request.method == "OPTIONS":
            return aiohttp.web.Response(status=200)
        return await handler(request)

    if request.method == "OPTIONS":
        response = aiohttp.web.Response(status=200)
    else:
        response = await handler(request)

    if origin and origin in allowed:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"

    response.headers["Access-Control-Allow-Methods"] = (
        "GET, POST, PUT, DELETE, OPTIONS, PATCH"
    )
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    response.headers["Access-Control-Max-Age"] = "86400"
    return response


def setup_middlewares(app: "Application"):
    app.middlewares.append(cors_middleware)
    app.middlewares.append(auth_middleware)
    app.middlewares.append(error_handling_middleware)
    app.middlewares.append(validation_middleware)
