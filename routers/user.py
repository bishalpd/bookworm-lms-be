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

from schemas.user import (
    AdminUserCreate,
    UserUpdate,
    UserResponse,
    UserDetailResponse,
    UserStatusUpdate,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services import user_service

from utils.response import success_response

router = APIRouter(
    prefix="/users",
    tags=["User Management"],
)


# GET ALL USERS
@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[UserResponse]],
)
async def get_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    role: Literal["admin", "member"] | None = Query(None),
    is_active: bool | None = Query(True),
    sort_by: Literal["id", "name", "created_at"] = Query("created_at"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    users = await user_service.get_users(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        role=role,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return success_response(
        message="Users retrieved successfully",
        data=users,
    )


# GET USER DETAILS
@router.get(
    "/{user_id}",
    response_model=APIResponse[UserDetailResponse],
)
async def get_user_by_id(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    user = await user_service.get_user_by_id(
        user_id=user_id,
        db=db,
    )

    return success_response(
        message="User retrieved successfully",
        data=UserDetailResponse.model_validate(user),
    )


# CREATE USER
@router.post(
    "",
    response_model=APIResponse[UserDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_user(
    user_data: AdminUserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    user = await user_service.create_user(
        user_data=user_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="User created successfully",
        status_code=status.HTTP_201_CREATED,
        data=UserDetailResponse.model_validate(user),
    )


# UPDATE USER
@router.patch(
    "/{user_id}",
    response_model=APIResponse[UserDetailResponse],
)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    user = await user_service.update_user(
        user_id=user_id,
        user_data=user_data,
        db=db,
    )

    return success_response(
        message="User updated successfully",
        data=UserDetailResponse.model_validate(user),
    )


# UPDATE USER STATUS
@router.patch(
    "/{user_id}/status",
    response_model=APIResponse[UserResponse],
)
async def update_user_status(
    user_id: int,
    status_data: UserStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    user = await user_service.update_user_status(
        user_id=user_id,
        is_active=status_data.is_active,
        current_user=current_user,
        db=db,
    )

    message = (
        "User activated successfully"
        if status_data.is_active
        else "User deactivated successfully"
    )

    return success_response(
        message=message,
        data=UserResponse.model_validate(user),
    )


# DELETE USER
@router.delete(
    "/{user_id}",
    response_model=APIResponse[None],
)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    await user_service.delete_user(
        user_id=user_id,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="User deleted successfully",
    )
