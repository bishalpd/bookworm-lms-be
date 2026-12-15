from typing import Literal

from fastapi import HTTPException, status

from sqlalchemy import select, or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from models.book import Book
from models.author import Author
from models.category import Category
from models.user import User

from schemas.book import (
    BookCreate,
    BookUpdate,
    BookResponse,
)

from utils.pagination import paginate


async def get_book_or_404(
    book_id: int,
    db: AsyncSession,
    active_only: bool = False,
) -> Book:

    query = (
        select(Book)
        .options(
            selectinload(Book.author),
            selectinload(Book.category),
            selectinload(Book.creator).selectinload(User.role),
        )
        .where(Book.id == book_id)
    )

    if active_only:
        query = query.where(Book.is_active.is_(True))

    book = await db.scalar(query)

    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )

    return book


async def validate_author(
    author_id: int,
    db: AsyncSession,
) -> Author:

    author = await db.get(
        Author,
        author_id,
    )

    if author is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Author not found",
        )

    if not author.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected author is inactive",
        )

    return author


async def validate_category(
    category_id: int,
    db: AsyncSession,
) -> Category:

    category = await db.get(
        Category,
        category_id,
    )

    if category is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Category not found",
        )

    if not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected category is inactive",
        )

    return category


async def check_duplicate_isbn(
    isbn: str | None,
    db: AsyncSession,
    exclude_book_id: int | None = None,
):

    if isbn is None:
        return

    query = select(Book.id).where(Book.isbn == isbn)

    if exclude_book_id is not None:
        query = query.where(Book.id != exclude_book_id)

    existing_id = await db.scalar(query)

    if existing_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A book with this ISBN already exists",
        )


async def commit_book_changes(
    db: AsyncSession,
):

    try:
        await db.commit()

    except IntegrityError as exc:

        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Book data conflicts with an existing record",
        ) from exc


async def get_books(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    search: str | None = None,
    author_id: int | None = None,
    category_id: int | None = None,
    language: str | None = None,
    is_active: bool | None = True,
    sort_by: Literal[
        "id",
        "name",
        "created_at",
        "publication_year",
    ] = "created_at",
    sort_order: Literal[
        "asc",
        "desc",
    ] = "desc",
):

    query = select(Book).options(
        selectinload(Book.author),
        selectinload(Book.category),
    )

    # Search
    if search and search.strip():

        search = search.strip()

        escaped_search = (
            search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        search_term = f"%{escaped_search}%"

        conditions = [
            Book.name.ilike(search_term, escape="\\"),
            Book.isbn.ilike(search_term, escape="\\"),
            Book.author.has(Author.name.ilike(search_term, escape="\\")),
            Book.category.has(Category.name.ilike(search_term, escape="\\")),
        ]

        if search.isascii() and search.isdigit() and len(search) <= 10:
            numeric_id = int(search)

            if numeric_id <= 2147483647:
                conditions.append(Book.id == numeric_id)

        query = query.where(or_(*conditions))

    # Author filter
    if author_id is not None:
        query = query.where(Book.author_id == author_id)

    # Category filter
    if category_id is not None:
        query = query.where(Book.category_id == category_id)

    # Language filter
    if language and language.strip():
        query = query.where(func.lower(Book.language) == language.strip().lower())

    # Status filter
    if is_active is not None:
        query = query.where(Book.is_active == is_active)

    # Sorting
    sort_columns = {
        "id": Book.id,
        "name": Book.name,
        "created_at": Book.created_at,
        "publication_year": Book.publication_year,
    }

    sort_column = sort_columns[sort_by]

    if sort_order == "asc":

        query = query.order_by(
            sort_column.asc().nulls_last(),
            Book.id.asc(),
        )

    else:

        query = query.order_by(
            sort_column.desc().nulls_last(),
            Book.id.desc(),
        )

    return await paginate(
        db=db,
        query=query,
        schema=BookResponse,
        page=page,
        page_size=page_size,
    )


async def get_book_by_id(
    book_id: int,
    db: AsyncSession,
    active_only: bool = False,
) -> Book:

    return await get_book_or_404(
        book_id=book_id,
        db=db,
        active_only=active_only,
    )


async def create_book(
    book_data: BookCreate,
    current_user: User,
    db: AsyncSession,
) -> Book:

    await validate_author(
        author_id=book_data.author_id,
        db=db,
    )

    await validate_category(
        category_id=book_data.category_id,
        db=db,
    )

    await check_duplicate_isbn(
        isbn=book_data.isbn,
        db=db,
    )

    new_book = Book(
        **book_data.model_dump(),
        is_active=True,
        created_by=current_user.id,
    )

    db.add(new_book)

    await commit_book_changes(db)

    await db.refresh(new_book)

    return await get_book_or_404(
        book_id=new_book.id,
        db=db,
    )


async def update_book(
    book_id: int,
    book_data: BookUpdate,
    db: AsyncSession,
) -> Book:

    book = await get_book_or_404(
        book_id=book_id,
        db=db,
    )

    update_data = book_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if "author_id" in update_data:

        await validate_author(
            author_id=update_data["author_id"],
            db=db,
        )

    if "category_id" in update_data:

        await validate_category(
            category_id=update_data["category_id"],
            db=db,
        )

    if "isbn" in update_data:

        await check_duplicate_isbn(
            isbn=update_data["isbn"],
            db=db,
            exclude_book_id=book.id,
        )

    for field, value in update_data.items():

        setattr(
            book,
            field,
            value,
        )

    await commit_book_changes(db)

    await db.refresh(book)

    return await get_book_or_404(
        book_id=book.id,
        db=db,
    )


async def update_book_status(
    book_id: int,
    is_active: bool,
    db: AsyncSession,
) -> Book:

    book = await get_book_or_404(
        book_id=book_id,
        db=db,
    )

    if is_active:

        await validate_author(
            author_id=book.author_id,
            db=db,
        )

        await validate_category(
            category_id=book.category_id,
            db=db,
        )

    book.is_active = is_active

    await commit_book_changes(db)

    await db.refresh(book)

    return await get_book_or_404(
        book_id=book.id,
        db=db,
    )


async def delete_book(
    book_id: int,
    db: AsyncSession,
) -> None:

    await update_book_status(
        book_id=book_id,
        is_active=False,
        db=db,
    )
