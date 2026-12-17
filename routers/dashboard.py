from fastapi import APIRouter, Depends, Query

from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db

from models.user import User

from dependencies.auth import require_roles

from schemas.dashboard import MemberDashboardResponse, AdminDashboardResponse

from schemas.response import APIResponse

from services import dashboard_service

from utils.response import success_response

router = APIRouter(
    prefix="/dashboard",
    tags=["Dashboard"],
)


@router.get(
    "/member",
    response_model=APIResponse[MemberDashboardResponse],
)
async def get_member_dashboard(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("member")),
):

    dashboard = await dashboard_service.get_member_dashboard(
        member_id=current_user.id,
        db=db,
    )

    return success_response(
        message="Member dashboard retrieved successfully",
        data=dashboard,
    )


@router.get(
    "/admin",
    response_model=APIResponse[AdminDashboardResponse],
)
async def get_admin_dashboard(
    overdue_limit: int = Query(
        5,
        ge=1,
        le=50,
    ),
    admin_limit: int = Query(
        5,
        ge=1,
        le=50,
    ),
    branch_limit: int = Query(
        5,
        ge=1,
        le=50,
    ),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    dashboard = await dashboard_service.get_admin_dashboard(
        db=db,
        overdue_limit=overdue_limit,
        admin_limit=admin_limit,
        branch_limit=branch_limit,
    )

    return success_response(
        message="Admin dashboard retrieved successfully",
        data=dashboard,
    )
