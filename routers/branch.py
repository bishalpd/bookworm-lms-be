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

from schemas.branch import (
    BranchCreate,
    BranchUpdate,
    BranchResponse,
    BranchDetailResponse,
    BranchStatusUpdate,
)

from schemas.response import (
    APIResponse,
    PaginatedResponse,
)

from services import branch_service

from utils.response import success_response

router = APIRouter(
    prefix="/branches",
    tags=["Branch Management"],
)


# GET ALL BRANCHES
@router.get(
    "",
    response_model=APIResponse[PaginatedResponse[BranchResponse]],
)
async def get_branches(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    is_active: bool = Query(True),
    sort_by: Literal["id", "name", "created_at"] = Query("created_at"),
    sort_order: Literal["asc", "desc"] = Query("desc"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    # Members can only retrieve active branches
    if current_user.role.name != "admin":
        is_active = True

    branches = await branch_service.get_branches(
        db=db,
        page=page,
        page_size=page_size,
        search=search,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return success_response(
        message="Branches retrieved successfully",
        data=branches,
    )


# GET BRANCH DETAILS
@router.get(
    "/{branch_id}",
    response_model=APIResponse[BranchResponse | BranchDetailResponse],
)
async def get_branch_by_id(
    branch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "member")),
):

    is_admin = current_user.role.name == "admin"

    branch = await branch_service.get_branch_by_id(
        branch_id=branch_id,
        db=db,
        active_only=not is_admin,
    )

    if is_admin:
        data = BranchDetailResponse.model_validate(branch)
    else:
        data = BranchResponse.model_validate(branch)

    return success_response(
        message="Branch retrieved successfully",
        data=data,
    )


# CREATE BRANCH
@router.post(
    "",
    response_model=APIResponse[BranchDetailResponse],
    status_code=status.HTTP_201_CREATED,
)
async def create_branch(
    branch_data: BranchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    branch = await branch_service.create_branch(
        branch_data=branch_data,
        current_user=current_user,
        db=db,
    )

    return success_response(
        message="Branch created successfully",
        status_code=status.HTTP_201_CREATED,
        data=BranchDetailResponse.model_validate(branch),
    )


# UPDATE BRANCH
@router.patch(
    "/{branch_id}",
    response_model=APIResponse[BranchDetailResponse],
)
async def update_branch(
    branch_id: int,
    branch_data: BranchUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    branch = await branch_service.update_branch(
        branch_id=branch_id,
        branch_data=branch_data,
        db=db,
    )

    return success_response(
        message="Branch updated successfully",
        data=BranchDetailResponse.model_validate(branch),
    )


# UPDATE BRANCH STATUS
@router.patch(
    "/{branch_id}/status",
    response_model=APIResponse[BranchResponse],
)
async def update_branch_status(
    branch_id: int,
    status_data: BranchStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    branch = await branch_service.update_branch_status(
        branch_id=branch_id,
        is_active=status_data.is_active,
        db=db,
    )

    message = (
        "Branch activated successfully"
        if status_data.is_active
        else "Branch deactivated successfully"
    )

    return success_response(
        message=message,
        data=BranchResponse.model_validate(branch),
    )


# DELETE BRANCH
@router.delete(
    "/{branch_id}",
    response_model=APIResponse[None],
)
async def delete_branch(
    branch_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    await branch_service.delete_branch(
        branch_id=branch_id,
        db=db,
    )

    return success_response(
        message="Branch deleted successfully",
    )
