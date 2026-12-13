from math import ceil
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import Select

from schemas.response import PaginatedResponse

T = TypeVar("T", bound=BaseModel)


async def paginate(
    db: AsyncSession,
    query: Select,
    schema: type[T],
    page: int = 1,
    page_size: int = 10,
) -> PaginatedResponse[T]:

    # Count matching records
    count_query = select(func.count()).select_from(query.order_by(None).subquery())

    total = await db.scalar(count_query) or 0

    # Calculate pagination offset
    offset = (page - 1) * page_size

    # Apply pagination
    paginated_query = query.offset(offset).limit(page_size)

    result = await db.execute(paginated_query)

    records = result.scalars().unique().all()

    # Convert SQLAlchemy models to Pydantic schemas
    items = [schema.model_validate(record) for record in records]

    return PaginatedResponse[T](
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=ceil(total / page_size),
    )
