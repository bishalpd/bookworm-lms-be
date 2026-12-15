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

from schemas.category import (
    CategoryCreate,
    CategoryUpdate,
    CategoryResponse,
    CategoryDetailResponse,
)

from schemas.master_data import (
    MasterDataStatusUpdate,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services.category_service import category_service

from utils.response import success_response

router = APIRouter(
    prefix="/categories",
    tags=["Category Management"],
)


@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[CategoryResponse]],
)
async def get_categories(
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

    categories = await category_service.get_all(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return success_response(
        message="Categories retrieved successfully",
        data=categories,
    )


@router.get(
    "/{category_id}",
    response_model=APIResponse[CategoryResponse | CategoryDetailResponse],
)
async def get_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    is_admin = current_user.role.name == "admin"

    category = await category_service.get_or_404(
        resource_id=category_id,
        db=db,
        active_only=not is_admin,
    )

    data = (
        CategoryDetailResponse.model_validate(category)
        if is_admin
        else CategoryResponse.model_validate(category)
    )

    return success_response(
        message="Category retrieved successfully",
        data=data,
    )


@router.post(
    "",
    response_model=APIResponse[CategoryDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_category(
    category_data: CategoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    category = await category_service.create(
        data=category_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Category created successfully",
        status_code=status.HTTP_201_CREATED,
        data=CategoryDetailResponse.model_validate(category),
    )


@router.patch(
    "/{category_id}",
    response_model=APIResponse[CategoryDetailResponse],
)
async def update_category(
    category_id: int,
    category_data: CategoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    category = await category_service.update(
        resource_id=category_id,
        data=category_data,
        db=db,
    )

    return success_response(
        message="Category updated successfully",
        data=CategoryDetailResponse.model_validate(category),
    )


@router.patch(
    "/{category_id}/status",
    response_model=APIResponse[CategoryResponse],
)
async def update_category_status(
    category_id: int,
    status_data: MasterDataStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    category = await category_service.update_status(
        resource_id=category_id,
        is_active=status_data.is_active,
        db=db,
    )

    return success_response(
        message=(
            "Category activated successfully"
            if status_data.is_active
            else "Category deactivated successfully"
        ),
        data=CategoryResponse.model_validate(category),
    )


@router.delete(
    "/{category_id}",
    response_model=APIResponse[None],
)
async def delete_category(
    category_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    await category_service.delete(
        resource_id=category_id,
        db=db,
    )

    return success_response(
        message="Category deleted successfully",
    )
