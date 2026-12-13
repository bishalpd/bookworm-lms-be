from typing import TypeVar
from fastapi import status
from fastapi.responses import JSONResponse
from fastapi.encoders import jsonable_encoder

from schemas.response import APIResponse

T = TypeVar("T")


def success_response(
    message: str = "Operation successful",
    data: T | None = None,
    status_code: int = status.HTTP_200_OK,
) -> APIResponse[T]:

    return APIResponse(
        success=True, status_code=status_code, message=message, data=data
    )


def error_response(
    message: str = "Operation failed",
    status_code: int = status.HTTP_400_BAD_REQUEST,
    data=None,
) -> JSONResponse:

    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(
            {
                "success": False,
                "status_code": status_code,
                "message": message,
                "data": data,
            }
        ),
    )
