import typing
from logging import getLogger

if typing.TYPE_CHECKING:
    from app.web.app import Application


class BaseAccessor:
    def __init__(self, app: "Application", *args, **kwargs):
        self.app = app
        self.logger = getLogger("accessor")

        app.on_startup.append(self.connect)
        app.on_cleanup.append(self.disconnect)

    async def connect(self, app: "Application"):
        self.logger.info(f"Connecting {self.__class__.__name__}")
        try:
            await self.__on_connect()
            self.logger.info(
                f"Successfully connected {self.__class__.__name__}"
            )
        except Exception as e:
            self.logger.error(
                f"Failed to connect {self.__class__.__name__}: {e}"
            )
            raise

    async def disconnect(self, app: "Application"):
        self.logger.info(f"Disconnecting {self.__class__.__name__}")
        try:
            await self.__on_disconnect()
            self.logger.info(
                f"Successfully disconnected {self.__class__.__name__}"
            )
        except Exception as e:
            self.logger.error(
                f"Failed to disconnect {self.__class__.__name__}: {e}"
            )
            raise

    async def __on_connect(self):
        return

    async def __on_disconnect(self):
        return
