import asyncio
import random

from sqlalchemy import select, func

from core.config import settings
from db.database import SessionLocal, engine

from models.book import Book
from models.branch import Branch
from models.user import User
from models.role import Role

from models.book_copy import (
    BookCopy,
    BookCopyStatus,
)

import models

ADMIN_ID = 1

MIN_COPIES = 3
MAX_COPIES = 10

BRANCHES_PER_BOOK = 3


async def seed_book_copies():

    if settings.APP_ENV != "development":

        raise RuntimeError("Inventory seeding is only allowed in development")

    rng = random.Random(42)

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

        books = (
            await db.scalars(
                select(Book).where(Book.is_active.is_(True)).order_by(Book.id.asc())
            )
        ).all()

        branches = (
            await db.scalars(
                select(Branch)
                .where(Branch.is_active.is_(True))
                .order_by(Branch.id.asc())
            )
        ).all()

        if not books:

            raise RuntimeError("Please seed books first")

        if not branches:

            raise RuntimeError("Please seed branches first")

        created = 0
        skipped = 0

        for book in books:

            selected_branches = rng.sample(
                branches,
                min(
                    BRANCHES_PER_BOOK,
                    len(branches),
                ),
            )

            for branch in selected_branches:

                quantity = rng.randint(
                    MIN_COPIES,
                    MAX_COPIES,
                )

                existing_count = await db.scalar(
                    select(func.count(BookCopy.id)).where(
                        BookCopy.book_id == book.id,
                        BookCopy.branch_id == branch.id,
                    )
                )

                if existing_count:

                    skipped += 1

                    print(f"Skipped: {book.name} " f"at {branch.name}")

                    continue

                copies = [
                    BookCopy(
                        book_id=book.id,
                        branch_id=branch.id,
                        accession_number=(
                            f"BW-SEED-{book.id}-" f"{branch.id}-{index + 1}"
                        ),
                        status=BookCopyStatus.AVAILABLE,
                        created_by=admin.id,
                    )
                    for index in range(quantity)
                ]

                db.add_all(copies)

                created += quantity

                print(
                    f"Preparing {quantity} copies "
                    f"of {book.name} "
                    f"at {branch.name}"
                )

        await db.commit()

        print(
            f"Inventory seeding completed: "
            f"{created} copies created, "
            f"{skipped} existing allocations skipped."
        )


async def main():

    try:
        await seed_book_copies()

    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
