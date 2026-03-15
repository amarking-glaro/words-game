from __future__ import annotations

import asyncio
from logging import getLogger
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from aiohttp import ClientTimeout
from aiohttp.client import ClientSession

from app.tg_api.dataclasses import (
    AnswerCallbackResponse,
    EditMessageResponse,
    GetUpdatesResponse,
    SendMessageResponse,
)

if TYPE_CHECKING:
    from app.context import BotContext


MAX_RETRIES = 5
REQUEST_TIMEOUT = 10


class TGApiAccessor:
    def __init__(self, ctx: BotContext, session: ClientSession) -> None:
        self.ctx = ctx
        self.logger = getLogger(__name__)
        self.session = session

    def _url(self, method: str, params: dict | None = None) -> str:
        base = f"{self.ctx.tg_api_path}{self.ctx.tg_token}/{method}"
        if params:
            return f"{base}?{urlencode(params)}"
        return base

    async def _post(self, method: str, payload: dict) -> dict:
        """POST с retry на 429 и 5xx"""
        url = self._url(method)
        timeout = ClientTimeout(total=REQUEST_TIMEOUT)
        for attempt in range(MAX_RETRIES):
            try:
                async with self.session.post(
                    url, json=payload, timeout=timeout
                ) as resp:
                    if resp.status == 429:
                        retry_after = int(resp.headers.get("Retry-After", "5"))
                        self.logger.warning(
                            "TG 429 on %s, retry after %ds", method, retry_after
                        )
                        await asyncio.sleep(retry_after)
                        continue

                    if resp.status >= 500:
                        delay = 2**attempt
                        self.logger.warning(
                            "TG %d on %s, retry in %ds",
                            resp.status,
                            method,
                            delay,
                        )
                        await asyncio.sleep(delay)
                        continue

                    data = await resp.json()
                    self.logger.debug("TG %s - %s", method, data)
                    return data

            except TimeoutError:
                delay = 2**attempt
                self.logger.warning(
                    "TG timeout on %s, retry in %ds", method, delay
                )
                await asyncio.sleep(delay)

        self.logger.error("TG %s failed after %d attempts", method, MAX_RETRIES)
        return {"ok": False, "result": None}

    async def _get(self, method: str, params: dict | None = None) -> dict:
        url = self._url(method, params)
        timeout = ClientTimeout(total=(self.ctx.tg_poll_timeout or 25) + 5)
        try:
            async with self.session.get(
                url, timeout=timeout
            ) as resp:
                return await resp.json()
        except TimeoutError:
            self.logger.warning("TG GET timeout on %s", method)
            return {"ok": False, "result": []}
        except Exception:
            self.logger.exception("TG GET error on %s", method)
            return {"ok": False, "result": []}

    async def get_updates(
        self,
        offset: int | None = None,
        timeout: int = 0,
    ) -> dict:
        params: dict = {}
        if offset is not None:
            params["offset"] = offset
        if timeout:
            params["timeout"] = timeout
        return await self._get("getUpdates", params)

    async def get_updates_in_objects(
        self,
        offset: int | None = None,
        timeout: int = 0,
    ) -> GetUpdatesResponse:
        data = await self.get_updates(offset=offset, timeout=timeout)
        return GetUpdatesResponse.Schema().load(data)

    async def send_message(
        self,
        chat_id: int,
        text: str,
        inline_keyboard: list | None = None,
        parse_mode: str = "HTML",
    ) -> SendMessageResponse:
        payload: dict = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if inline_keyboard:
            payload["reply_markup"] = {"inline_keyboard": inline_keyboard}
        data = await self._post("sendMessage", payload)
        return SendMessageResponse.Schema().load(data)

    async def edit_message_text(
        self,
        chat_id: int,
        message_id: int,
        text: str,
        inline_keyboard: list | None = None,
        parse_mode: str = "HTML",
    ) -> EditMessageResponse:
        payload: dict = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode,
        }
        if inline_keyboard:
            payload["reply_markup"] = {"inline_keyboard": inline_keyboard}
        data = await self._post("editMessageText", payload)
        return EditMessageResponse.Schema().load(data)

    async def answer_callback_query(
        self,
        callback_query_id: int,
        text: str,
        show_alert: bool = False,
    ) -> AnswerCallbackResponse:
        payload = {
            "callback_query_id": callback_query_id,
            "text": text,
            "show_alert": show_alert,
        }
        data = await self._post("answerCallbackQuery", payload)
        if not data.get("ok"):
            self.logger.warning(
                "answerCallbackQuery failed: %s", data.get("description", "")
            )
            return AnswerCallbackResponse(ok=False, result=False)
        return AnswerCallbackResponse.Schema().load(data)
