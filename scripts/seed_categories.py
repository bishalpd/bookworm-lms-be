"""Development-only categories seeder. Run from the project root."""
import asyncio

from sqlalchemy import select, func

from core.config import settings
from db.database import SessionLocal, engine
from models.category import Category
from models.user import User
from models.role import Role
import models

ADMIN_ID = 1

CATEGORIES = [{'name': 'Fiction', 'description': 'Fictional stories and novels'},
 {'name': 'Non-Fiction', 'description': 'Books based on facts and real events'},
 {'name': 'Science Fiction', 'description': 'Science and futuristic stories'},
 {'name': 'Mystery', 'description': 'Mystery and detective stories'},
 {'name': 'Thriller', 'description': 'Suspenseful stories'},
 {'name': 'Romance', 'description': 'Love and relationships'},
 {'name': 'History', 'description': 'Historical events and civilizations'},
 {'name': 'Biography', 'description': 'Life stories of notable individuals'},
 {'name': 'Poetry', 'description': 'Poems and literary collections'},
 {'name': "Children's Literature", 'description': 'Books for children'},
 {'name': 'Education', 'description': 'Educational and academic books'},
 {'name': 'Science', 'description': 'Scientific knowledge and discoveries'},
 {'name': 'Technology', 'description': 'Computing and technology'},
 {'name': 'Business and Economics',
  'description': 'Business, finance and economics'},
 {'name': 'Religion and Philosophy',
  'description': 'Religious and philosophical literature'},
 {'name': 'Self Development', 'description': 'Personal growth and development'},
 {'name': 'Travel', 'description': 'Travel experiences and destinations'},
 {'name': 'Fantasy', 'description': 'Imaginary worlds and magic'},
 {'name': 'Short Stories', 'description': 'Collections of short fiction'},
 {'name': 'Liberation War',
  'description': "Books about Bangladesh's Liberation War"}]


async def seed_categories():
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
        for data in CATEGORIES:
            existing = await db.scalar(
                select(Category.id)
                .where(func.lower(Category.name) == func.lower(data["name"]))
                .limit(1)
            )
            if existing is not None:
                skipped += 1
                print(f"Skipped: {data['name']}")
                continue

            db.add(Category(**data, is_active=True, created_by=admin.id))
            created += 1

        await db.commit()
        print(f"Categories seeded: {created} created, {skipped} skipped.")


async def main():
    try:
        await seed_categories()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
