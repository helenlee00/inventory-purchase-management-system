import logging
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from warehouse_inventory_backend.common.exceptions import AppError

logger = logging.getLogger(__name__)


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: Any | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "details": details}},
        headers=headers,
    )


def _status_code_name(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).name
    except ValueError:
        return "ERROR"


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return _error_response(exc.status_code, exc.code, exc.message, exc.details)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    message = exc.detail if isinstance(exc.detail, str) else HTTPStatus(exc.status_code).phrase
    return _error_response(
        exc.status_code,
        _status_code_name(exc.status_code),
        message,
        headers=getattr(exc, "headers", None),
    )


_REQUEST_LOCATIONS = {"body", "query", "path", "header", "cookie"}


def _validation_detail(err: dict[str, Any]) -> dict[str, Any]:
    """("body", "items", 0, "quantity") -> field "items.0.quantity", location "body"."""
    loc = list(err.get("loc", ()))
    location = loc.pop(0) if loc and loc[0] in _REQUEST_LOCATIONS else None
    return {
        "field": ".".join(str(part) for part in loc) or None,
        "location": location,
        "message": err.get("msg", ""),
        "type": err.get("type", ""),
    }


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    details = [_validation_detail(err) for err in exc.errors()]
    return _error_response(422, "VALIDATION_ERROR", "Request validation failed", details)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return _error_response(500, "INTERNAL_SERVER_ERROR", "An unexpected error occurred")


class UnhandledErrorMiddleware(BaseHTTPMiddleware):
    """Turn unexpected errors into our JSON 500 *inside* CORSMiddleware.

    Starlette answers an unhandled error from its outermost layer, outside CORS, so the
    response has no CORS headers: the browser hides it and axios only says
    "Network Error". Answering here keeps the CORS headers and the JSON error shape.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        try:
            return await call_next(request)
        except Exception as exc:
            return await unhandled_exception_handler(request, exc)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
