import logging

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from utils.response import error_response

logger = logging.getLogger(__name__)


async def http_exception_handler(request: Request, exc: HTTPException):
    response = error_response(
        message=(exc.detail if isinstance(exc.detail, str) else "Request failed"),
        status_code=exc.status_code,
        data=(None if isinstance(exc.detail, str) else exc.detail),
    )

    if exc.headers:
        response.headers.update(exc.headers)

    return response


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []

    for error in exc.errors():
        errors.append(
            {
                "field": ".".join(str(item) for item in error["loc"]),
                "message": error["msg"],
            }
        )

    return error_response(
        message="Validation failed",
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        data=errors,
    )


async def general_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled application error", exc_info=exc)

    return error_response(
        message="Internal server error",
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
