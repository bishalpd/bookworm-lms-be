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

from schemas.author import (
    AuthorCreate,
    AuthorUpdate,
    AuthorResponse,
    AuthorDetailResponse,
)

from schemas.master_data import (
    MasterDataStatusUpdate,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services.author_service import author_service

from utils.response import success_response

router = APIRouter(
    prefix="/authors",
    tags=["Author Management"],
)


@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[AuthorResponse]],
)
async def get_authors(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    is_active: bool = Query(True),
    sort_by: Literal["id", "name", "created_at"] = Query("name"),
    sort_order: Literal["asc", "desc"] = Query("asc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    if current_user.role.name != "admin":
        is_active = True

    authors = await author_service.get_all(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return success_response(
        message="Authors retrieved successfully",
        data=authors,
    )


@router.get(
    "/{author_id}",
    response_model=APIResponse[AuthorResponse | AuthorDetailResponse],
)
async def get_author(
    author_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    is_admin = current_user.role.name == "admin"

    author = await author_service.get_or_404(
        resource_id=author_id,
        db=db,
        active_only=not is_admin,
    )

    data = (
        AuthorDetailResponse.model_validate(author)
        if is_admin
        else AuthorResponse.model_validate(author)
    )

    return success_response(
        message="Author retrieved successfully",
        data=data,
    )


@router.post(
    "",
    response_model=APIResponse[AuthorDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_author(
    author_data: AuthorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    author = await author_service.create(
        data=author_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Author created successfully",
        status_code=status.HTTP_201_CREATED,
        data=AuthorDetailResponse.model_validate(author),
    )


@router.patch(
    "/{author_id}",
    response_model=APIResponse[AuthorDetailResponse],
)
async def update_author(
    author_id: int,
    author_data: AuthorUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    author = await author_service.update(
        resource_id=author_id,
        data=author_data,
        db=db,
    )

    return success_response(
        message="Author updated successfully",
        data=AuthorDetailResponse.model_validate(author),
    )


@router.patch(
    "/{author_id}/status",
    response_model=APIResponse[AuthorResponse],
)
async def update_author_status(
    author_id: int,
    status_data: MasterDataStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    author = await author_service.update_status(
        resource_id=author_id,
        is_active=status_data.is_active,
        db=db,
    )

    return success_response(
        message=(
            "Author activated successfully"
            if status_data.is_active
            else "Author deactivated successfully"
        ),
        data=AuthorResponse.model_validate(author),
    )


@router.delete(
    "/{author_id}",
    response_model=APIResponse[None],
)
async def delete_author(
    author_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    await author_service.delete(
        resource_id=author_id,
        db=db,
    )

    return success_response(
        message="Author deleted successfully",
    )
