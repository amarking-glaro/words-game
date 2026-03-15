from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from app.web.app import Application


def setup_handlers(app: Application) -> None:
    from app.game.game_handlers import GameHandlers
    from app.game.scheduler import RoundScheduler
    from app.store.rabbit.messages import IncomingKey

    handlers = GameHandlers(app)
    scheduler = RoundScheduler(app)

    app.game_handlers = handlers
    app.scheduler = scheduler

    rabbit = app.store.rabbit
    rabbit.register(IncomingKey.GAME_CREATE, handlers.handle_game_create)
    rabbit.register(IncomingKey.GAME_JOIN, handlers.handle_game_join)
    rabbit.register(IncomingKey.GAME_START, handlers.handle_game_start)
    rabbit.register(IncomingKey.GAME_STOP, handlers.handle_game_stop)
    rabbit.register(IncomingKey.ROUND_WORD_SUBMIT, handlers.handle_word_submit)
    rabbit.register(IncomingKey.ROUND_VOTE, handlers.handle_vote)

    app.on_startup.append(lambda _: scheduler.start())
    app.on_cleanup.append(lambda _: scheduler.stop())
