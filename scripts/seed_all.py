import asyncio

from core.config import settings
from db.database import engine

from scripts.seed_roles import seed_roles
from scripts.seed_users import seed_users
from scripts.seed_branches import seed_branches
from scripts.seed_authors import seed_authors
from scripts.seed_categories import seed_categories
from scripts.seed_books import seed_books
from scripts.seed_book_copies import seed_book_copies


async def seed_all():

    if settings.APP_ENV != "development":
        raise RuntimeError("Seeding is only allowed in development")

    try:

        await seed_roles()
        await seed_users()
        await seed_branches()
        await seed_authors()
        await seed_categories()
        await seed_books()
        await seed_book_copies()
        print("Database seeding completed successfully")

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_all())
