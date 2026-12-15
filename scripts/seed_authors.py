"""Development-only authors seeder. Run from the project root."""

import asyncio

from sqlalchemy import select, func

from core.config import settings
from db.database import SessionLocal, engine
from models.author import Author
from models.user import User
from models.role import Role
import models

ADMIN_ID = 1

AUTHORS = [
    {"name": "Humayun Ahmed"},
    {"name": "Kazi Nazrul Islam"},
    {"name": "Rabindranath Tagore"},
    {"name": "Jibanananda Das"},
    {"name": "Begum Rokeya"},
    {"name": "Muhammed Zafar Iqbal"},
    {"name": "Syed Shamsul Haq"},
    {"name": "Shamsur Rahman"},
    {"name": "Sunil Gangopadhyay"},
    {"name": "Sarat Chandra Chattopadhyay"},
    {"name": "Bibhutibhushan Bandyopadhyay"},
    {"name": "Selina Hossain"},
    {"name": "Anisul Hoque"},
    {"name": "Ahmed Sofa"},
    {"name": "Akhtaruzzaman Elias"},
    {"name": "Hasan Azizul Huq"},
    {"name": "Shahidullah Kaiser"},
    {"name": "Zahir Raihan"},
    {"name": "Sufia Kamal"},
    {"name": "Abul Fazal"},
]


async def seed_authors():
    if settings.APP_ENV != "development":
        raise RuntimeError("Demo seeding is only allowed in development")

    async with SessionLocal() as db:
        admin = await db.scalar(
            select(User).where(
                User.id == ADMIN_ID,
                User.is_active.is_(True),
                User.role.has(Role.name == "admin"),
            )
        )
        if admin is None:
            raise RuntimeError(f"Active administrator {ADMIN_ID} not found")

        created = skipped = 0
        for data in AUTHORS:
            existing = await db.scalar(
                select(Author.id)
                .where(func.lower(Author.name) == func.lower(data["name"]))
                .limit(1)
            )
            if existing is not None:
                skipped += 1
                print(f"Skipped: {data['name']}")
                continue

            db.add(Author(**data, is_active=True, created_by=admin.id))
            created += 1

        await db.commit()
        print(f"Authors seeded: {created} created, {skipped} skipped.")


async def main():
    try:
        await seed_authors()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
