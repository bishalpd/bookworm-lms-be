from fastapi import APIRouter, Depends

from sqlalchemy.ext.asyncio import AsyncSession

from db.database import get_db
from models.user import User

from dependencies.auth import require_roles

from schemas.user import RoleResponse
from schemas.response import APIResponse

from services.role_service import get_roles

from utils.response import success_response

router = APIRouter(
    prefix="/roles",
    tags=["Role Management"],
)


@router.get(
    "",
    response_model=APIResponse[list[RoleResponse]],
)
async def list_roles(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
):

    roles = await get_roles(db)

    return success_response(
        message="Roles retrieved successfully",
        data=[RoleResponse.model_validate(role) for role in roles],
    )
