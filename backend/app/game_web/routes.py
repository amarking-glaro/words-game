from aiohttp.web_app import Application


def setup_routes(app: Application) -> None:
    from app.game_web.views import (
        ChatCollectionView,
        GameCollectionView,
        GameDetailView,
        GameJoinView,
        GameStartView,
        GameStopView,
        RulesView,
        VoteView,
        WordSubmitView,
    )

    app.router.add_view("/game_web/games", GameCollectionView)
    app.router.add_view("/game_web/games/{game_id:\\d+}", GameDetailView)
    app.router.add_view("/game_web/games/{game_id:\\d+}/join", GameJoinView)
    app.router.add_view("/game_web/games/{game_id:\\d+}/start", GameStartView)
    app.router.add_view("/game_web/games/{game_id:\\d+}/stop", GameStopView)
    app.router.add_view("/game_web/games/{game_id:\\d+}/words", WordSubmitView)
    app.router.add_view("/game_web/games/{game_id:\\d+}/votes", VoteView)
    app.router.add_view("/game_web/chats", ChatCollectionView)
    app.router.add_view("/game_web/chats/{chat_id:\\d+}/rules", RulesView)
