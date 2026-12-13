import asyncio

from sqlalchemy.dialects.postgresql import insert

from db.database import SessionLocal
from models.role import Role
import models


async def seed_roles():
    async with SessionLocal() as db:

        roles = [
            {"name": "admin", "description": "Library administrator"},
            {"name": "member", "description": "Registered library member"},
        ]

        statement = insert(Role).values(roles)

        statement = statement.on_conflict_do_nothing(index_elements=["name"])

        await db.execute(statement)
        await db.commit()

        print("Roles seeded successfully")


if __name__ == "__main__":
    asyncio.run(seed_roles())
