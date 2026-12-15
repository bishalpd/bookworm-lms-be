import asyncio

from sqlalchemy import select, func

from core.config import settings
from db.database import SessionLocal, engine

from models.book import Book
from models.author import Author
from models.category import Category
from models.user import User
from models.role import Role

import models

ADMIN_ID = 1


BOOKS = [
    ("Nondito Noroke", "Humayun Ahmed", "Fiction"),
    ("Shonkhonil Karagar", "Humayun Ahmed", "Fiction"),
    ("Debi", "Humayun Ahmed", "Mystery"),
    ("Misir Ali Unsolved", "Humayun Ahmed", "Mystery"),
    ("Aguner Poroshmoni", "Humayun Ahmed", "Liberation War"),
    ("Ami Topu", "Muhammed Zafar Iqbal", "Fiction"),
    ("Dipu Number Two", "Muhammed Zafar Iqbal", "Children's Literature"),
    ("Copotronic Sukh Dukkho", "Muhammed Zafar Iqbal", "Science Fiction"),
    ("Agni Bina", "Kazi Nazrul Islam", "Poetry"),
    ("Bisher Bashi", "Kazi Nazrul Islam", "Poetry"),
    ("Badhon Hara", "Kazi Nazrul Islam", "Fiction"),
    ("Gitanjali", "Rabindranath Tagore", "Poetry"),
    ("Gora", "Rabindranath Tagore", "Fiction"),
    ("Chokher Bali", "Rabindranath Tagore", "Fiction"),
    ("Shesher Kobita", "Rabindranath Tagore", "Romance"),
    ("Banalata Sen", "Jibanananda Das", "Poetry"),
    ("Ruposhi Bangla", "Jibanananda Das", "Poetry"),
    ("Padmarag", "Begum Rokeya", "Fiction"),
    ("Abarodhbasini", "Begum Rokeya", "Non-Fiction"),
    ("Pather Panchali", "Bibhutibhushan Bandyopadhyay", "Fiction"),
    ("Aparajito", "Bibhutibhushan Bandyopadhyay", "Fiction"),
    ("Chander Pahar", "Bibhutibhushan Bandyopadhyay", "Fiction"),
    ("Devdas", "Sarat Chandra Chattopadhyay", "Romance"),
    ("Srikanta", "Sarat Chandra Chattopadhyay", "Fiction"),
    ("Pather Dabi", "Sarat Chandra Chattopadhyay", "Fiction"),
    ("Hajar Bachhar Dhore", "Zahir Raihan", "Fiction"),
    ("Arek Falgun", "Zahir Raihan", "Fiction"),
    ("Kobor", "Zahir Raihan", "Short Stories"),
    ("Chilekothar Sepai", "Akhtaruzzaman Elias", "Fiction"),
    ("Khoabnama", "Akhtaruzzaman Elias", "Fiction"),
    ("Surjo Dighal Bari", "Abu Ishaque", "Fiction"),
    ("Hangor Nodi Grenade", "Selina Hossain", "Liberation War"),
    ("Maa", "Anisul Hoque", "Liberation War"),
    ("Omkar", "Ahmed Sofa", "Fiction"),
    ("Joddopi Amar Guru", "Ahmed Sofa", "Biography"),
    ("Sareng Bou", "Shahidullah Kaiser", "Fiction"),
    ("Sangshaptak", "Shahidullah Kaiser", "Fiction"),
    ("Agunpakhi", "Hasan Azizul Huq", "Fiction"),
    ("Sanjher Maya", "Sufia Kamal", "Poetry"),
    ("Nishiddho Loban", "Syed Shamsul Haq", "Liberation War"),
]


async def seed_books():

    if settings.APP_ENV != "development":
        raise RuntimeError("Book seeding is only allowed in development")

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

        authors = (
            await db.scalars(select(Author).where(Author.is_active.is_(True)))
        ).all()

        categories = (
            await db.scalars(select(Category).where(Category.is_active.is_(True)))
        ).all()

        author_map = {}

        for author in authors:

            key = author.name.strip().casefold()

            author_map.setdefault(key, []).append(author.id)

        category_map = {
            category.name.strip().casefold(): category.id for category in categories
        }

        created = 0
        skipped = 0
        missing = 0

        for name, author_name, category_name in BOOKS:

            author_ids = author_map.get(
                author_name.casefold(),
                [],
            )

            category_id = category_map.get(category_name.casefold())

            if len(author_ids) != 1 or category_id is None:

                missing += 1

                print(f"Skipped: {name} - " "Missing or ambiguous author/category")

                continue

            author_id = author_ids[0]

            existing_id = await db.scalar(
                select(Book.id)
                .where(
                    func.lower(Book.name) == name.lower(),
                    Book.author_id == author_id,
                )
                .limit(1)
            )

            if existing_id is not None:

                skipped += 1

                print(f"Already exists: {name}")

                continue

            book = Book(
                name=name,
                author_id=author_id,
                category_id=category_id,
                language="Bangla",
                is_active=True,
                created_by=admin.id,
            )

            db.add(book)

            created += 1

            print(f"Preparing book: {name}")

        await db.commit()

        print(
            f"Book seeding completed: "
            f"{created} created, "
            f"{skipped} already exist, "
            f"{missing} missing dependencies."
        )


async def main():

    try:
        await seed_books()

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
