from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models.role import Role


async def get_roles(db: AsyncSession):

    result = await db.execute(select(Role).order_by(Role.id.asc()))

    return result.scalars().all()
