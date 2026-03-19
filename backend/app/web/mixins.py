from aiohttp.web_exceptions import HTTPUnauthorized
from aiohttp.web_response import StreamResponse

from app.web.app import View
from app.game_web.tg_auth import verify_jwt
from app.web.utils import error_json_response


class AuthRequiredMixin(View):
    async def _iter(self) -> StreamResponse:
        if self.request.admin is None:
            raise HTTPUnauthorized

        return await super()._iter()


class GameWebView(View):
    async def _iter(self):
        jwt_secret = self.request.app.config.mini_app_jwt_secret
        if jwt_secret is None:
            return error_json_response(
                http_status=503,
                status="service_unavailable",
                message="MINI_APP_JWT_SECRET not configured",
            )
        auth_header = self.request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return error_json_response(
                http_status=401,
                status="unauthorized",
                message="Missing Bearer token",
            )
        token = auth_header[len("Bearer "):]
        try:
            self.tg_user = verify_jwt(token, jwt_secret)
        except ValueError as e:
            return error_json_response(
                http_status=401,
                status="unauthorized",
                message=str(e),
            )
        return await super()._iter()

    @property
    def rabbit(self):
        return self.store.rabbit

    @property
    def scheduler(self):
        return self.request.app.scheduler
