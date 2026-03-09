from aiohttp_apispec import request_schema, response_schema

from aiohttp.web_exceptions import (
    HTTPOk,
    HTTPUnauthorized,
    HTTPForbidden,
    HTTPNotFound,
)

from aiohttp_session import new_session

from app.admin.schemes import (
    AdminRequestSchema,
    AdminSchema,
    AdminResponseSchema,
    AdminErrorResponseSchema,
)
from app.web.app import View
from app.web.utils import json_response, error_json_response
from app.web.mixins import AuthRequiredMixin


class AdminLoginView(View):
    @request_schema(AdminRequestSchema)
    @response_schema(AdminResponseSchema, HTTPOk.status_code)
    @response_schema(AdminErrorResponseSchema, HTTPForbidden.status_code)
    @response_schema(AdminErrorResponseSchema, HTTPNotFound.status_code)
    async def post(self):
        email, password = self.data["email"], self.data["password"]
        admin = await self.store.admin.get_by_email(email)
        if not admin:
            return error_json_response(
                http_status=HTTPNotFound.status_code,
                status="not_found",
                message="Admin not found",
            )
        elif not admin.is_password_valid(password):
            return error_json_response(
                http_status=HTTPForbidden.status_code,
                status="forbidden",
                message="Invalid credentials",
            )
        admin_data = AdminSchema().dump(admin)
        session_cookie = await new_session(request=self.request)
        session_cookie["admin"] = admin_data
        return json_response(data=admin_data)


class AdminCurrentView(AuthRequiredMixin, View):
    @response_schema(AdminResponseSchema, HTTPOk.status_code)
    @response_schema(AdminErrorResponseSchema, HTTPUnauthorized.status_code)
    @response_schema(AdminErrorResponseSchema, HTTPForbidden.status_code)
    async def get(self):
        return json_response(data=AdminSchema().dump(self.request.admin))
