import typing

import aiohttp

from app.store.database.database import Database

if typing.TYPE_CHECKING:
    from app.web.app import Application


class Store:
    def __init__(self, app: "Application"):
            from app.store.admin.accessor import AdminAccessor
            from app.store.game.accessor import GameAccessor
            from app.store.rabbit.accessor import RabbitAccessor
            from app.store.dictionary.accessor import DictionaryAccessor

            self.admin = AdminAccessor(app)
            self.rabbit = RabbitAccessor(app)
            self.game = GameAccessor(app)
            self.dictionary = DictionaryAccessor(app)
            self.http_session: aiohttp.ClientSession | None = None


def setup_store(app: "Application"):
    app.database = Database(app)
    app.on_startup.append(app.database.connect)
    app.on_cleanup.append(app.database.disconnect)
    app.store = Store(app)
    app.on_startup.append(_start_store)
    app.on_cleanup.append(_stop_store)
    app.on_startup.append(lambda a: app.store.rabbit.start())
    app.on_cleanup.append(lambda a: app.store.rabbit.stop())


async def _start_store(app: "Application"):
    app.store.http_session = aiohttp.ClientSession()
    await app.store.dictionary.connect(app)


async def _stop_store(app: "Application"):
    if app.store.http_session:
        await app.store.http_session.close()
