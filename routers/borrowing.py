from fastapi import (
    APIRouter,
    Depends,
    Query,
    status,
)

from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db

from models.user import User
from models.borrowing import BorrowingStatus

from dependencies.auth import require_roles

from schemas.borrowing import (
    BorrowingCreate,
    BorrowingReturn,
    BorrowingResponse,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services import borrowing_service

from utils.response import success_response

router = APIRouter(
    prefix="/borrowings",
    tags=["Borrowing & Return Management"],
)


@router.post(
    "",
    response_model=APIResponse[BorrowingResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_borrowing(
    borrowing_data: BorrowingCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("member")),
):

    borrowing = await borrowing_service.create_borrowing(
        borrowing_data=borrowing_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Books borrowed successfully",
        status_code=status.HTTP_201_CREATED,
        data=borrowing,
    )


@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[BorrowingResponse]],
)
async def get_borrowings(
    page: int = Query(1, ge=1),
    page_size: int = Query(
        10,
        ge=1,
        le=100,
    ),
    member_id: int | None = Query(
        None,
        gt=0,
    ),
    branch_id: int | None = Query(
        None,
        gt=0,
    ),
    borrowing_status: BorrowingStatus | None = Query(
        None,
        alias="status",
    ),
    overdue_only: bool = Query(False),
    search: str | None = Query(
        None,
        max_length=100,
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    borrowings = await borrowing_service.get_borrowings(
        db=db,
        page=page,
        page_size=page_size,
        member_id=member_id,
        branch_id=branch_id,
        borrowing_status=borrowing_status,
        overdue_only=overdue_only,
        search=search,
    )

    return success_response(
        message="Borrowings retrieved successfully",
        data=borrowings,
    )


@router.get(
    "/me",
    response_model=APIResponse[PaginatedResponse[BorrowingResponse]],
)
async def get_my_borrowings(
    page: int = Query(1, ge=1),
    page_size: int = Query(
        10,
        ge=1,
        le=100,
    ),
    borrowing_status: BorrowingStatus | None = Query(
        None,
        alias="status",
    ),
    overdue_only: bool = Query(False),
    outstanding_only: bool = Query(False),
    has_returns: bool = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("member")),
    search: str | None = Query(
        None,
        max_length=100,
    ),
):

    borrowings = await borrowing_service.get_borrowings(
        db=db,
        page=page,
        page_size=page_size,
        member_id=current_user.id,
        borrowing_status=borrowing_status,
        overdue_only=overdue_only,
        outstanding_only=outstanding_only,
        has_returns=has_returns,
    )

    return success_response(
        message="Your borrowings retrieved successfully",
        data=borrowings,
    )


@router.get(
    "/overdue",
    response_model=APIResponse[PaginatedResponse[BorrowingResponse]],
)
async def get_overdue_borrowings(
    page: int = Query(1, ge=1),
    page_size: int = Query(
        10,
        ge=1,
        le=100,
    ),
    branch_id: int | None = Query(
        None,
        gt=0,
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    borrowings = await borrowing_service.get_borrowings(
        db=db,
        page=page,
        page_size=page_size,
        branch_id=branch_id,
        overdue_only=True,
    )

    return success_response(
        message="Overdue borrowings retrieved successfully",
        data=borrowings,
    )


@router.get(
    "/{borrowing_id}",
    response_model=APIResponse[BorrowingResponse],
)
async def get_borrowing_details(
    borrowing_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    member_id = None

    if current_user.role.name == "member":

        member_id = current_user.id

    borrowing = await borrowing_service.get_borrowing_or_404(
        borrowing_id=borrowing_id,
        member_id=member_id,
        db=db,
    )

    return success_response(
        message="Borrowing retrieved successfully",
        data=BorrowingResponse.model_validate(borrowing),
    )


@router.post(
    "/{borrowing_id}/return",
    response_model=APIResponse[BorrowingResponse],
)
async def return_books(
    borrowing_id: int,
    return_data: BorrowingReturn,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    borrowing = await borrowing_service.return_books(
        borrowing_id=borrowing_id,
        return_data=return_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Books returned successfully",
        data=borrowing,
    )
