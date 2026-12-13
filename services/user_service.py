from typing import Literal

from fastapi import HTTPException, status

from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import User
from models.role import Role

from schemas.user import (
    AdminUserCreate,
    UserUpdate,
    UserResponse,
)

from core.security import hash_password
from utils.pagination import paginate


async def get_user_or_404(
    user_id: int,
    db: AsyncSession,
) -> User:

    query = (
        select(User)
        .options(
            selectinload(User.role),
            selectinload(User.creator).selectinload(User.role),
        )
        .where(User.id == user_id)
    )

    result = await db.execute(query)

    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    return user


async def check_duplicate_user(
    db: AsyncSession,
    email: str,
    username: str,
    exclude_user_id: int | None = None,
):

    query = select(User).where(
        or_(
            User.email == email,
            User.username == username,
        )
    )

    if exclude_user_id is not None:
        query = query.where(User.id != exclude_user_id)

    result = await db.execute(query)

    existing_user = result.scalars().first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already exists",
        )


async def commit_user_changes(db: AsyncSession):

    try:
        await db.commit()

    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User data conflicts with an existing record",
        )


async def get_users(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = True,
    sort_by: Literal["id", "name", "created_at"] = "created_at",
    sort_order: Literal["asc", "desc"] = "desc",
):

    query = select(User).options(selectinload(User.role))

    # Search by ID, name, email or username
    if search and search.strip():

        search = search.strip()

        escaped_search = (
            search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        search_term = f"%{escaped_search}%"

        conditions = [
            User.name.ilike(search_term, escape="\\"),
            User.email.ilike(search_term, escape="\\"),
            User.username.ilike(search_term, escape="\\"),
        ]

        if search.isascii() and search.isdigit():
            numeric_id = int(search)

            if numeric_id <= 2147483647:
                conditions.append(User.id == numeric_id)

        query = query.where(or_(*conditions))

    # Filter by role
    if role:
        query = query.where(User.role.has(Role.name == role.lower()))

    # Filter by account status
    if is_active is not None:
        query = query.where(User.is_active == is_active)

    # Sorting
    sort_columns = {
        "id": User.id,
        "name": User.name,
        "created_at": User.created_at,
    }

    sort_column = sort_columns[sort_by]

    if sort_order == "asc":
        query = query.order_by(
            sort_column.asc(),
            User.id.asc(),
        )
    else:
        query = query.order_by(
            sort_column.desc(),
            User.id.desc(),
        )

    return await paginate(
        db=db,
        query=query,
        schema=UserResponse,
        page=page,
        page_size=page_size,
    )


async def get_user_by_id(
    user_id: int,
    db: AsyncSession,
) -> User:

    return await get_user_or_404(
        user_id=user_id,
        db=db,
    )


async def create_user(
    user_data: AdminUserCreate,
    current_user: User,
    db: AsyncSession,
) -> User:

    email = user_data.email.strip().lower()
    username = user_data.username.strip().lower()

    await check_duplicate_user(
        db=db,
        email=email,
        username=username,
    )

    # New users created from the UI are members
    result = await db.execute(select(Role).where(Role.name == "member"))

    member_role = result.scalar_one_or_none()

    if not member_role:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Default member role is not configured",
        )

    new_user = User(
        name=user_data.name.strip(),
        email=email,
        username=username,
        hashed_password=hash_password(user_data.password),
        role_id=member_role.id,
        is_active=True,
        is_verified=False,
        created_by=current_user.id,
    )

    db.add(new_user)

    await commit_user_changes(db)

    await db.refresh(new_user)

    return await get_user_or_404(
        user_id=new_user.id,
        db=db,
    )


async def update_user(
    user_id: int,
    user_data: UserUpdate,
    db: AsyncSession,
) -> User:

    user = await get_user_or_404(
        user_id=user_id,
        db=db,
    )

    # Only manage member accounts through this module
    if user.role.name == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator accounts cannot be modified here",
        )

    update_data = user_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "email" in update_data:
        update_data["email"] = update_data["email"].strip().lower()

    if "username" in update_data:
        update_data["username"] = update_data["username"].strip().lower()

    if "name" in update_data:
        update_data["name"] = update_data["name"].strip()

        if len(update_data["name"]) < 2:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Name must contain at least 2 characters",
            )

    await check_duplicate_user(
        db=db,
        email=update_data.get("email", user.email),
        username=update_data.get("username", user.username),
        exclude_user_id=user.id,
    )

    # Handle password separately
    password = update_data.pop("password", None)

    if password:
        user.hashed_password = hash_password(password)

    # Reset verification if email changes
    if "email" in update_data and update_data["email"] != user.email:
        user.is_verified = False

    # Update remaining fields
    for field, value in update_data.items():
        setattr(user, field, value)

    await commit_user_changes(db)

    await db.refresh(user)

    return await get_user_or_404(
        user_id=user.id,
        db=db,
    )


async def update_user_status(
    user_id: int,
    is_active: bool,
    current_user: User,
    db: AsyncSession,
) -> User:

    user = await get_user_or_404(
        user_id=user_id,
        db=db,
    )

    if user.id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own account status",
        )

    if user.role.name == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator account status cannot be modified here",
        )

    user.is_active = is_active

    await db.commit()
    await db.refresh(user)

    return await get_user_or_404(
        user_id=user.id,
        db=db,
    )


async def delete_user(
    user_id: int,
    current_user: User,
    db: AsyncSession,
) -> None:

    await update_user_status(
        user_id=user_id,
        is_active=False,
        current_user=current_user,
        db=db,
    )
