import base64
from asyncio import Queue
from typing import TYPE_CHECKING

import fernet
from aiohttp.web import (
    Application as AiohttpApplication,
    Request as AiohttpRequest,
    View as AiohttpView,
)
from aiohttp_apispec import setup_aiohttp_apispec
from aiohttp_session import setup as session_setup
from aiohttp_session.cookie_storage import EncryptedCookieStorage

from app.game import setup_handlers
from app.store import Store, setup_store
from app.store.database.database import Database
from app.web.config import Config, setup_config
from app.web.logger import setup_logging
from app.web.mw import setup_middlewares
from app.web.routes import setup_routes

if TYPE_CHECKING:
    from app.game.game_handlers import GameHandlers
    from app.game.scheduler import RoundScheduler
# from app.game.game_handlers import GameHandlers
# from app.game.scheduler import RoundScheduler


class Application(AiohttpApplication):
    config: Config | None = None
    store: Store | None = None
    queue: Queue | None = None
    database: Database | None = None
    # game_handlers: GameHandlers
    # scheduler: RoundScheduler
    game_handlers: "GameHandlers"
    scheduler: "RoundScheduler"


class Request(AiohttpRequest):
    @property
    def app(self) -> Application:
        return super().app()


class View(AiohttpView):
    @property
    def request(self) -> Request:
        return super().request

    @property
    def database(self) -> Database:
        return self.request.app.database

    @property
    def store(self) -> Store:
        return self.request.app.store

    @property
    def queue(self) -> Queue:
        return self.request.app.queue

    @property
    def data(self) -> dict:
        return self.request.get("data", {})


app = Application()


def setup_app(config_path: str) -> Application:
    setup_logging(app)
    setup_config(app, config_path)
    fernet_key = fernet.Fernet.generate_key()
    secret_key = base64.urlsafe_b64decode(fernet_key)
    session_setup(
        app,
        EncryptedCookieStorage(
            secret_key,
            cookie_name=app.config.session.cookie_name,
            max_age=app.config.session.lifetime,
            httponly=app.config.session.http_only,
            secure=app.config.session.secure,
        ),
    )
    setup_routes(app)
    setup_aiohttp_apispec(
        app, title="TG Game Bot", url="/docs/json", swagger_path="/docs"
    )
    setup_middlewares(app)
    setup_store(app)
    setup_handlers(app)
    return app
