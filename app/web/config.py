import os
import typing
from dataclasses import dataclass

import yaml
from dotenv import load_dotenv

if typing.TYPE_CHECKING:
    from app.web.app import Application


@dataclass
class SessionConfig:
    lifetime: int
    cookie_name: str
    http_only: bool
    secure: bool


@dataclass
class AdminConfig:
    email: str
    password: str


@dataclass
class BotConfig:
    token: str
    api_path: str
    polling_timeout: int


@dataclass
class DatabaseConfig:
    host: str
    port: int
    user: str
    password: str
    database: str


@dataclass
class Broker:
    host: str
    port: int
    user: str
    password: str


@dataclass
class Config:
    admin: AdminConfig
    session: SessionConfig | None = None
    bot: BotConfig | None = None
    database: DatabaseConfig | None = None
    broker: Broker | None = None


def setup_config(app: "Application", config_path: str):
    with open(config_path, "r") as f:
        raw_config = yaml.safe_load(f)
    load_dotenv()
    bot_token = os.getenv("BOT_TOKEN")
    api_path = os.getenv("API_PATH")
    app.config = Config(
        session=SessionConfig(
            lifetime=raw_config["session"]["lifetime"],
            cookie_name=raw_config["session"]["cookie_name"],
            http_only=raw_config["session"]["http_only"],
            secure=raw_config["session"]["secure"],
        ),
        admin=AdminConfig(
            email=raw_config["admin"]["email"],
            password=raw_config["admin"]["password"],
        ),
        bot=BotConfig(
            token=bot_token,
            api_path=api_path,
            polling_timeout=raw_config["bot"]["polling_timeout"],
        ),
        database=DatabaseConfig(**raw_config["database"]),
        broker=Broker(**raw_config["broker"]),
    )
