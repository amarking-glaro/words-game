from aiohttp.web_app import Application

__all__ = ("setup_routes",)


def setup_routes(application: Application):
    import app.admin.routes
    import app.game_web.routes
    import app.users.routes

    app.users.routes.register_urls(application)
    app.admin.routes.setup_routes(application)
    app.game_web.routes.setup_routes(application)
