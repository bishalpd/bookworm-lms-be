from fastapi import APIRouter, Depends

from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db

from models.user import User

from dependencies.auth import require_roles

from schemas.dashboard import MemberDashboardResponse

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
