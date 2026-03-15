import logging
import os
from asyncio import AbstractEventLoop
from collections.abc import AsyncIterator, Iterator

import pytest
from aiohttp.test_utils import loop_context
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.store import Store
from app.store.database.sqlalchemy_base import BaseModel
from app.web.app import Application, setup_app
from app.web.config import Config

from .fixtures import *


@pytest.fixture(scope="session")
def event_loop() -> Iterator[AbstractEventLoop]:
    with loop_context() as _loop:
        yield _loop


@pytest.fixture(scope="session")
def application(event_loop: AbstractEventLoop) -> Application:
    app = setup_app(
        config_path=os.path.join(
            os.path.abspath(os.path.dirname(__file__)), "config.yml"
        )
    )
    app.on_startup.clear()
    app.on_shutdown.clear()
    app.on_cleanup.clear()

    event_loop.run_until_complete(app.database.connect())
    yield app
    event_loop.run_until_complete(app.database.disconnect())


@pytest.fixture
def store(application: Application) -> Store:
    return application.store


@pytest.fixture
def db_sessionmaker(
    application: Application,
) -> async_sessionmaker[AsyncSession]:
    return application.database.session


@pytest.fixture
def db_engine(application: Application) -> AsyncEngine:
    return application.database.engine


@pytest.fixture(autouse=True)
async def clear_db(application: Application) -> AsyncIterator[None]:
    try:
        yield
    except Exception as err:
        logging.warning(err)
    finally:
        table_names = ", ".join(
            f'"{t.name}"' for t in BaseModel.metadata.sorted_tables
        )
        async with AsyncSession(application.database.engine) as session:
            async with session.begin():
                await session.execute(
                    text(
                        f"TRUNCATE TABLE {table_names} "
                        "RESTART IDENTITY CASCADE"
                    )
                )


@pytest.fixture
def config(application: Application) -> Config:
    return application.config
