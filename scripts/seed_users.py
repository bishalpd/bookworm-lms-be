import asyncio

from sqlalchemy import select, or_

from db.database import SessionLocal
from models.user import User
from models.role import Role
from core.security import hash_password

import models


USERS = [
    {
        "name": "System Administrator",
        "username": "admin",
        "email": "admin@bookworm.example",
        "password": "123456789",
        "role": "admin",
    },
    {
        "name": "John Doe",
        "username": "johndoe",
        "email": "john@example.com",
        "password": "123456789",
        "role": "member",
    },
    {
        "name": "Jane Doe",
        "username": "janedoe",
        "email": "jane@example.com",
        "password": "123456789",
        "role": "member",
    },
]


async def seed_users():

    async with SessionLocal() as db:

        for user_data in USERS:

            # Check whether user already exists
            result = await db.execute(
                select(User).where(
                    or_(
                        User.email == user_data["email"],
                        User.username == user_data["username"],
                    )
                )
            )

            existing_user = result.scalars().first()

            if existing_user:
                print(
                    f"User already exists: {user_data['email']}"
                )
                continue

            # Find associated role
            role_result = await db.execute(
                select(Role).where(
                    Role.name == user_data["role"]
                )
            )

            role = role_result.scalar_one_or_none()

            if not role:
                raise RuntimeError(
                    f"Role not found: {user_data['role']}. "
                    "Please seed roles first."
                )

            # Create user
            new_user = User(
                name=user_data["name"],
                username=user_data["username"],
                email=user_data["email"],
                hashed_password=hash_password(
                    user_data["password"]
                ),
                role_id=role.id,
                is_active=True,
                is_verified=True,
            )

            db.add(new_user)

            print(f"Preparing user: {user_data['email']}")

        await db.commit()

        print("User seeding completed successfully.")


if __name__ == "__main__":
    from core.config import settings

    if settings.APP_ENV != "development":
        raise RuntimeError(
            "Demo user seeding is only allowed in development."
        )

    asyncio.run(seed_users())