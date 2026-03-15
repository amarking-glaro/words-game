import typing

from app.store.database.database import Database

if typing.TYPE_CHECKING:
    from app.web.app import Application


class Store:
    def __init__(self, app: "Application"):
            from app.store.admin.accessor import AdminAccessor
            from app.store.game.accessor import GameAccessor
            from app.store.rabbit.accessor import RabbitAccessor

            self.admin = AdminAccessor(app)
            self.rabbit = RabbitAccessor(app)
            self.game = GameAccessor(app)


def setup_store(app: "Application"):
    app.database = Database(app)
    app.on_startup.append(app.database.connect)
    app.on_cleanup.append(app.database.disconnect)
    app.store = Store(app)
    app.on_startup.append(lambda a: app.store.rabbit.start())
    app.on_cleanup.append(lambda a: app.store.rabbit.stop())
