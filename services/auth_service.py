from fastapi import HTTPException, status

from sqlalchemy import select, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import User
from models.role import Role

from schemas.user import UserCreate
from schemas.auth import ChangePasswordRequest

from core.security import hash_password, verify_password, create_access_token


async def register_user(user_data: UserCreate, db: AsyncSession) -> User:

    email = str(user_data.email).lower()
    username = user_data.username.lower()

    result = await db.execute(
        select(User).where(or_(User.email == email, User.username == username))
    )

    existing_user = result.scalars().first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already exists",
        )

    result = await db.execute(select(Role).where(Role.name == "member"))

    member_role = result.scalar_one_or_none()

    if not member_role:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Default member role is not configured",
        )

    new_user = User(
        name=user_data.name,
        username=username,
        email=email,
        hashed_password=hash_password(user_data.password),
        role=member_role,
    )

    db.add(new_user)

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already exists",
        )

    await db.refresh(new_user)
    await db.refresh(new_user, ["role"])

    return new_user


async def authenticate_user(username: str, password: str, db: AsyncSession) -> dict:

    identifier = username.strip().lower()

    result = await db.execute(
        select(User).where(or_(User.email == identifier, User.username == identifier))
    )

    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive"
        )

    access_token = create_access_token(user_id=user.id, role=user.role.name)

    return {"access_token": access_token, "token_type": "bearer"}


async def change_password(
    user: User, password_data: ChangePasswordRequest, db: AsyncSession
) -> dict:

    if not verify_password(password_data.current_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    if verify_password(password_data.new_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different",
        )

    user.hashed_password = hash_password(password_data.new_password)

    await db.commit()

    return {"message": "Password changed successfully"}
