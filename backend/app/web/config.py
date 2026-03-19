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
class CorsConfig:
    allowed_origins: list[str]


@dataclass
class Config:
    admin: AdminConfig
    session: SessionConfig | None = None
    bot: BotConfig | None = None
    database: DatabaseConfig | None = None
    broker: Broker | None = None
    cors: CorsConfig | None = None
    mini_app_jwt_secret: str | None = None


def read_secret(name: str) -> str:
    file_path = os.getenv(f"{name}_FILE")
    if file_path:
        with open(file_path) as f:
            return f.read().strip()
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Secret '{name}' not found: "
            f"set {name}_FILE (Swarm) or {name} (dev)"
        )
    return value


def setup_config(app: "Application", config_path: str):
    with open(config_path, "r") as f:
        raw_config = yaml.safe_load(f)
    try:
        DB_PASSWORD = read_secret("DB_PASSWORD")
    except RuntimeError:
        DB_PASSWORD = raw_config["database"].get("password", "")
    try:
        RABBIT_PASSWORD = read_secret("RABBIT_PASSWORD")
    except RuntimeError:
        RABBIT_PASSWORD = raw_config["broker"].get("password", "")
    try:
        MINI_APP_JWT_SECRET = read_secret("MINI_APP_JWT_SECRET")
    except RuntimeError:
        MINI_APP_JWT_SECRET = None
    raw_config["database"]["password"] = DB_PASSWORD
    raw_config["broker"]["password"] = RABBIT_PASSWORD
    cors_raw = raw_config.get("cors", {})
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
        database=DatabaseConfig(**raw_config["database"]),
        broker=Broker(**raw_config["broker"]),
        cors=CorsConfig(
            allowed_origins=cors_raw.get("allowed_origins", []),
        ),
        mini_app_jwt_secret=MINI_APP_JWT_SECRET,
    )
