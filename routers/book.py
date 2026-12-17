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

from dependencies.auth import require_roles

from schemas.book import (
    BookCreate,
    BookUpdate,
    BookResponse,
    BookDetailResponse,
    BookStatusUpdate,
    BookListResponse,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services import book_service

from utils.response import success_response
from schemas.book_copy import (
    BookAvailabilityResponse,
)

from services import book_copy_service

router = APIRouter(
    prefix="/books",
    tags=["Book Management"],
)


@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[BookListResponse]],
)
async def get_books(
    page: int = Query(
        1,
        ge=1,
    ),
    page_size: int = Query(
        10,
        ge=1,
        le=100,
    ),
    search: str | None = Query(
        None,
        max_length=255,
    ),
    author_id: int | None = Query(
        None,
        gt=0,
    ),
    category_id: int | None = Query(
        None,
        gt=0,
    ),
    language: str | None = Query(
        None,
        max_length=50,
    ),
    branch_id: int | None = Query(
        None,
        gt=0,
    ),
    available_only: bool = Query(
        False,
    ),
    is_active: bool = Query(
        True,
    ),
    sort_by: Literal[
        "id",
        "name",
        "created_at",
        "publication_year",
        "total_quantity",
        "available_quantity",
    ] = Query("created_at"),
    sort_order: Literal[
        "asc",
        "desc",
    ] = Query("desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    is_admin = current_user.role.name == "admin"

    # Members cannot retrieve inactive books
    if not is_admin:

        is_active = True

    books = await book_service.get_books(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        author_id=author_id,
        category_id=category_id,
        language=language,
        is_active=is_active,
        branch_id=branch_id,
        available_only=available_only,
        active_branches_only=(not is_admin or available_only),
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return success_response(
        message="Books retrieved successfully",
        data=books,
    )


@router.get(
    "/{book_id}",
    response_model=APIResponse[BookDetailResponse | BookResponse],
)
async def get_book_by_id(
    book_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    is_admin = current_user.role.name == "admin"

    book = await book_service.get_book_by_id(
        book_id=book_id,
        db=db,
        active_only=not is_admin,
    )

    data = (
        BookDetailResponse.model_validate(book)
        if is_admin
        else BookResponse.model_validate(book)
    )

    return success_response(
        message="Book retrieved successfully",
        data=data,
    )


@router.post(
    "",
    response_model=APIResponse[BookDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_book(
    book_data: BookCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    book = await book_service.create_book(
        book_data=book_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Book created successfully",
        status_code=status.HTTP_201_CREATED,
        data=BookDetailResponse.model_validate(book),
    )


@router.patch(
    "/{book_id}",
    response_model=APIResponse[BookDetailResponse],
)
async def update_book(
    book_id: int,
    book_data: BookUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    book = await book_service.update_book(
        book_id=book_id,
        book_data=book_data,
        db=db,
    )

    return success_response(
        message="Book updated successfully",
        data=BookDetailResponse.model_validate(book),
    )


@router.patch(
    "/{book_id}/status",
    response_model=APIResponse[BookResponse],
)
async def update_book_status(
    book_id: int,
    status_data: BookStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    book = await book_service.update_book_status(
        book_id=book_id,
        is_active=status_data.is_active,
        db=db,
    )

    return success_response(
        message=(
            "Book activated successfully"
            if status_data.is_active
            else "Book deactivated successfully"
        ),
        data=BookResponse.model_validate(book),
    )


@router.delete(
    "/{book_id}",
    response_model=APIResponse[None],
)
async def delete_book(
    book_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    await book_service.delete_book(
        book_id=book_id,
        db=db,
    )

    return success_response(
        message="Book deleted successfully",
    )


@router.get(
    "/{book_id}/availability",
    response_model=APIResponse[BookAvailabilityResponse],
)
async def get_book_availability(
    book_id: int,
    branch_id: int | None = Query(
        None,
        gt=0,
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    availability = await book_copy_service.get_book_availability(
        book_id=book_id,
        db=db,
        branch_id=branch_id,
        active_only=(current_user.role.name != "admin"),
    )

    return success_response(
        message="Book availability retrieved successfully",
        data=availability,
    )
