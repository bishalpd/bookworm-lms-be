import asyncio

from sqlalchemy import select, func

from core.config import settings
from db.database import SessionLocal, engine
from models.branch import Branch
from models.user import User
from models.role import Role
import models

ADMIN_ID = 1

BRANCHES = [
    {
        "name": "Dhaka Central Library",
        "contact_no": "00000000001",
        "location": "Shahbag, Dhaka",
    },
    {
        "name": "Dhanmondi Library",
        "contact_no": "00000000002",
        "location": "Dhanmondi, Dhaka",
    },
    {
        "name": "Mirpur Public Library",
        "contact_no": "00000000003",
        "location": "Mirpur, Dhaka",
    },
    {
        "name": "Uttara Community Library",
        "contact_no": "00000000004",
        "location": "Uttara, Dhaka",
    },
    {
        "name": "Gulshan Library",
        "contact_no": "00000000005",
        "location": "Gulshan, Dhaka",
    },
    {
        "name": "Chattogram Central Library",
        "contact_no": "00000000006",
        "location": "GEC Circle, Chattogram",
    },
    {
        "name": "Sylhet Central Library",
        "contact_no": "00000000007",
        "location": "Zindabazar, Sylhet",
    },
    {
        "name": "Rajshahi Public Library",
        "contact_no": "00000000008",
        "location": "Shaheb Bazar, Rajshahi",
    },
    {
        "name": "Khulna Central Library",
        "contact_no": "00000000009",
        "location": "Shibbari, Khulna",
    },
    {
        "name": "Barishal Public Library",
        "contact_no": "00000000010",
        "location": "Sadar Road, Barishal",
    },
    {
        "name": "Rangpur Central Library",
        "contact_no": "00000000011",
        "location": "Jahaj Company More, Rangpur",
    },
    {
        "name": "Mymensingh Public Library",
        "contact_no": "00000000012",
        "location": "Town Hall, Mymensingh",
    },
    {
        "name": "Cumilla Community Library",
        "contact_no": "00000000013",
        "location": "Kandirpar, Cumilla",
    },
    {
        "name": "Bogura Public Library",
        "contact_no": "00000000014",
        "location": "Satmatha, Bogura",
    },
    {
        "name": "Cox's Bazar Public Library",
        "contact_no": "00000000015",
        "location": "Kolatoli, Cox's Bazar",
    },
]


async def seed_branches():
    if settings.APP_ENV != "development":
        raise RuntimeError("Branch seeding is only allowed in development")

    async with SessionLocal() as db:
        admin = await db.scalar(
            select(User).where(
                User.id == ADMIN_ID,
                User.is_active.is_(True),
                User.role.has(Role.name == "admin"),
            )
        )
        if admin is None:
            raise RuntimeError(f"Active administrator with ID {ADMIN_ID} not found")

        created = 0
        skipped = 0
        for branch_data in BRANCHES:
            existing_id = await db.scalar(
                select(Branch.id)
                .where(func.lower(Branch.name) == branch_data["name"].lower())
                .limit(1)
            )
            if existing_id is not None:
                skipped += 1
                print(f"Skipped: {branch_data['name']}")
                continue

            db.add(Branch(**branch_data, is_active=True, created_by=admin.id))
            created += 1

        await db.commit()
        print(f"Branch seeding completed: {created} created, {skipped} skipped.")


async def main():
    try:
        await seed_branches()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
