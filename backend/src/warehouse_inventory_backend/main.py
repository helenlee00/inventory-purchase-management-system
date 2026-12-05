from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from warehouse_inventory_backend import __version__
from warehouse_inventory_backend.api.v1.router import api_router
from warehouse_inventory_backend.common.error_handlers import (
    UnhandledErrorMiddleware,
    register_exception_handlers,
)
from warehouse_inventory_backend.core.config import get_settings
from warehouse_inventory_backend.middleware.request_id import RequestIDMiddleware


def create_app() -> FastAPI:
    settings = get_settings()

    # Do not pass debug=True: Starlette would then answer unhandled errors with a
    # plain-text traceback instead of our JSON error shape. Tracebacks still go to
    # the server log via the unhandled-exception handler.
    app = FastAPI(
        title=settings.app_name,
        version=__version__,
    )

    # Middleware added last runs first, so CORS wraps everything - including the
    # JSON 500 that UnhandledErrorMiddleware returns for unexpected errors.
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(RequestIDMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_v1_prefix)

    return app


app = create_app()
