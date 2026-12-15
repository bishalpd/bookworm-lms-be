from typing import Literal

from fastapi import HTTPException, status

from sqlalchemy import select, or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from models.branch import Branch
from models.user import User

from schemas.branch import (
    BranchCreate,
    BranchUpdate,
    BranchResponse,
)

from utils.pagination import paginate


async def get_branch_or_404(
    branch_id: int,
    db: AsyncSession,
    active_only: bool = False,
) -> Branch:

    query = (
        select(Branch)
        .options(selectinload(Branch.creator).selectinload(User.role))
        .where(Branch.id == branch_id)
    )

    if active_only:
        query = query.where(Branch.is_active.is_(True))

    result = await db.execute(query)

    branch = result.scalar_one_or_none()

    if not branch:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Branch not found",
        )

    return branch


async def check_duplicate_branch(
    name: str,
    db: AsyncSession,
    exclude_branch_id: int | None = None,
):

    query = select(Branch.id).where(func.lower(Branch.name) == name.lower())

    if exclude_branch_id is not None:
        query = query.where(Branch.id != exclude_branch_id)

    existing_branch = await db.scalar(query)

    if existing_branch is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Branch name already exists",
        )


async def commit_branch_changes(
    db: AsyncSession,
):

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Branch data conflicts with an existing record",
        )


async def get_branches(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    search: str | None = None,
    is_active: bool | None = True,
    sort_by: Literal["id", "name", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
):

    query = select(Branch)

    # Searching
    if search and search.strip():

        search = search.strip()

        escaped_search = (
            search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        search_term = f"%{escaped_search}%"

        conditions = [
            Branch.name.ilike(search_term, escape="\\"),
            Branch.location.ilike(search_term, escape="\\"),
            Branch.contact_no.ilike(search_term, escape="\\"),
        ]

        # Search by branch ID
        if search.isascii() and search.isdigit() and len(search) <= 10:
            numeric_id = int(search)

            if numeric_id <= 2147483647:
                conditions.append(Branch.id == numeric_id)

        query = query.where(or_(*conditions))

    # Status filtering
    if is_active is not None:
        query = query.where(Branch.is_active == is_active)

    # Sorting
    sort_columns = {
        "id": Branch.id,
        "name": Branch.name,
        "created_at": Branch.created_at,
    }

    sort_column = sort_columns[sort_by]

    if sort_order == "asc":

        query = query.order_by(
            sort_column.asc(),
            Branch.id.asc(),
        )

    else:

        query = query.order_by(
            sort_column.desc(),
            Branch.id.desc(),
        )

    return await paginate(
        db=db,
        query=query,
        schema=BranchResponse,
        page=page,
        page_size=page_size,
    )


async def get_branch_by_id(
    branch_id: int,
    db: AsyncSession,
    active_only: bool = False,
) -> Branch:

    return await get_branch_or_404(
        branch_id=branch_id,
        db=db,
        active_only=active_only,
    )


async def create_branch(
    branch_data: BranchCreate,
    current_user: User,
    db: AsyncSession,
) -> Branch:

    await check_duplicate_branch(
        name=branch_data.name,
        db=db,
    )

    new_branch = Branch(
        name=branch_data.name,
        contact_no=branch_data.contact_no,
        location=branch_data.location,
        is_active=True,
        created_by=current_user.id,
    )

    db.add(new_branch)

    await commit_branch_changes(db)

    await db.refresh(new_branch)

    return await get_branch_or_404(
        branch_id=new_branch.id,
        db=db,
    )


async def update_branch(
    branch_id: int,
    branch_data: BranchUpdate,
    db: AsyncSession,
) -> Branch:

    branch = await get_branch_or_404(
        branch_id=branch_id,
        db=db,
    )

    update_data = branch_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "name" in update_data:

        await check_duplicate_branch(
            name=update_data["name"],
            db=db,
            exclude_branch_id=branch.id,
        )

    for field, value in update_data.items():
        setattr(branch, field, value)

    await commit_branch_changes(db)

    await db.refresh(branch)

    return await get_branch_or_404(
        branch_id=branch.id,
        db=db,
    )


async def update_branch_status(
    branch_id: int,
    is_active: bool,
    db: AsyncSession,
) -> Branch:

    branch = await get_branch_or_404(
        branch_id=branch_id,
        db=db,
    )

    branch.is_active = is_active

    await commit_branch_changes(db)

    await db.refresh(branch)

    return await get_branch_or_404(
        branch_id=branch.id,
        db=db,
    )


async def delete_branch(
    branch_id: int,
    db: AsyncSession,
) -> None:

    await update_branch_status(
        branch_id=branch_id,
        is_active=False,
        db=db,
    )
