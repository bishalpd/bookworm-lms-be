from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    Query,
    status,
)

from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.user import User
from models.book_copy import BookCopyStatus

from dependencies.auth import require_roles

from schemas.book_copy import (
    BookCopyCreate,
    BookCopyBulkCreate,
    BookCopyUpdate,
    BookCopyStatusUpdate,
    BookCopyResponse,
    BookCopyDetailResponse,
    BookCopyBulkResponse,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services import book_copy_service

from utils.response import success_response

router = APIRouter(
    prefix="/book-copies",
    tags=["Book Copies & Inventory"],
)


@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[BookCopyResponse]],
)
async def get_book_copies(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=255),
    book_id: int | None = Query(None, gt=0),
    branch_id: int | None = Query(None, gt=0),
    copy_status: BookCopyStatus | None = Query(
        None,
        alias="status",
    ),
    sort_by: Literal[
        "id",
        "accession_number",
        "created_at",
    ] = Query("created_at"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    copies = await book_copy_service.get_book_copies(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        book_id=book_id,
        branch_id=branch_id,
        copy_status=copy_status,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return success_response(
        message="Book copies retrieved successfully",
        data=copies,
    )


@router.get(
    "/{copy_id}",
    response_model=APIResponse[BookCopyDetailResponse],
)
async def get_book_copy(
    copy_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    copy = await book_copy_service.get_copy_or_404(
        copy_id=copy_id,
        db=db,
    )

    return success_response(
        message="Book copy retrieved successfully",
        data=BookCopyDetailResponse.model_validate(copy),
    )


@router.post(
    "",
    response_model=APIResponse[BookCopyDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_book_copy(
    copy_data: BookCopyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    copy = await book_copy_service.create_book_copy(
        copy_data=copy_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Book copy created successfully",
        status_code=status.HTTP_201_CREATED,
        data=BookCopyDetailResponse.model_validate(copy),
    )


@router.post(
    "/bulk",
    response_model=APIResponse[BookCopyBulkResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_book_copies_bulk(
    copy_data: BookCopyBulkCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    copies = await book_copy_service.create_book_copies_bulk(
        copy_data=copy_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message=(f"{copies.quantity} book copies " "created successfully"),
        status_code=status.HTTP_201_CREATED,
        data=copies,
    )


@router.patch(
    "/{copy_id}",
    response_model=APIResponse[BookCopyDetailResponse],
)
async def update_book_copy(
    copy_id: int,
    copy_data: BookCopyUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    copy = await book_copy_service.update_book_copy(
        copy_id=copy_id,
        copy_data=copy_data,
        db=db,
    )

    return success_response(
        message="Book copy updated successfully",
        data=BookCopyDetailResponse.model_validate(copy),
    )


@router.patch(
    "/{copy_id}/status",
    response_model=APIResponse[BookCopyResponse],
)
async def update_book_copy_status(
    copy_id: int,
    status_data: BookCopyStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    copy = await book_copy_service.update_book_copy_status(
        copy_id=copy_id,
        new_status=status_data.status,
        db=db,
    )

    return success_response(
        message="Book copy status updated successfully",
        data=BookCopyResponse.model_validate(copy),
    )


@router.delete(
    "/{copy_id}",
    response_model=APIResponse[None],
)
async def delete_book_copy(
    copy_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    await book_copy_service.delete_book_copy(
        copy_id=copy_id,
        db=db,
    )

    return success_response(
        message="Book copy withdrawn successfully",
    )
