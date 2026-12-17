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
from models.branch import Branch
from models.book_copy import (
    BookCopy,
    BookCopyStatus,
)

from schemas.book import (
    BookCreate,
    BookUpdate,
    BookResponse,
    BookResponse,
    BookListResponse,
)
from schemas.response import PaginatedResponse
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


def build_inventory_subquery(
    branch_id: int | None = None,
    active_branches_only: bool = True,
):

    query = select(
        BookCopy.book_id.label("book_id"),
        func.count(BookCopy.id)
        .filter(BookCopy.status != BookCopyStatus.WITHDRAWN)
        .label("total_quantity"),
        func.count(BookCopy.id)
        .filter(BookCopy.status == BookCopyStatus.AVAILABLE)
        .label("available_quantity"),
        func.count(BookCopy.id)
        .filter(BookCopy.status == BookCopyStatus.BORROWED)
        .label("borrowed_quantity"),
        func.count(BookCopy.id)
        .filter(BookCopy.status == BookCopyStatus.DAMAGED)
        .label("damaged_quantity"),
        func.count(BookCopy.id)
        .filter(BookCopy.status == BookCopyStatus.LOST)
        .label("lost_quantity"),
        func.count(BookCopy.id)
        .filter(BookCopy.status == BookCopyStatus.WITHDRAWN)
        .label("withdrawn_quantity"),
    ).join(
        Branch,
        Branch.id == BookCopy.branch_id,
    )

    if branch_id is not None:

        query = query.where(BookCopy.branch_id == branch_id)

    if active_branches_only:

        query = query.where(Branch.is_active.is_(True))

    return query.group_by(BookCopy.book_id).subquery("book_inventory")


async def validate_inventory_branch(
    branch_id: int,
    db: AsyncSession,
    active_only: bool = True,
) -> Branch:

    branch = await db.get(
        Branch,
        branch_id,
    )

    if branch is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Branch not found",
        )

    if active_only and not branch.is_active:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Branch not found",
        )

    return branch


async def get_books(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    search: str | None = None,
    author_id: int | None = None,
    category_id: int | None = None,
    language: str | None = None,
    is_active: bool | None = True,
    branch_id: int | None = None,
    available_only: bool = False,
    active_branches_only: bool = True,
    sort_by: Literal[
        "id",
        "name",
        "created_at",
        "publication_year",
        "total_quantity",
        "available_quantity",
    ] = "created_at",
    sort_order: Literal[
        "asc",
        "desc",
    ] = "desc",
) -> PaginatedResponse[BookListResponse]:

    # Validate selected branch
    if branch_id is not None:

        await validate_inventory_branch(
            branch_id=branch_id,
            db=db,
            active_only=active_branches_only,
        )

    # Build aggregated inventory
    inventory = build_inventory_subquery(
        branch_id=branch_id,
        active_branches_only=active_branches_only,
    )

    # Replace NULL inventory values with zero
    total_quantity = func.coalesce(
        inventory.c.total_quantity,
        0,
    )

    available_quantity = func.coalesce(
        inventory.c.available_quantity,
        0,
    )

    # Main book query
    query = (
        select(Book)
        .options(
            selectinload(Book.author),
            selectinload(Book.category),
        )
        .outerjoin(
            inventory,
            inventory.c.book_id == Book.id,
        )
    )

    # Search filter
    if search and search.strip():

        search = search.strip()

        escaped_search = (
            search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        search_term = f"%{escaped_search}%"

        conditions = [
            Book.name.ilike(
                search_term,
                escape="\\",
            ),
            Book.isbn.ilike(
                search_term,
                escape="\\",
            ),
            Book.author.has(
                Author.name.ilike(
                    search_term,
                    escape="\\",
                )
            ),
            Book.category.has(
                Category.name.ilike(
                    search_term,
                    escape="\\",
                )
            ),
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

    # Active status filter
    if is_active is not None:

        query = query.where(Book.is_active == is_active)

    # Only books stocked in the selected branch
    if branch_id is not None:

        query = query.where(total_quantity > 0)

    # Only books with available physical copies
    if available_only:

        query = query.where(
            available_quantity > 0,
            Book.is_active.is_(True),
        )

    # Sorting
    sort_columns = {
        "id": Book.id,
        "name": Book.name,
        "created_at": Book.created_at,
        "publication_year": Book.publication_year,
        "total_quantity": total_quantity,
        "available_quantity": available_quantity,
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

    # Reuse existing pagination utility
    paginated_books = await paginate(
        db=db,
        query=query,
        schema=BookResponse,
        page=page,
        page_size=page_size,
    )

    # Retrieve IDs from the current page only
    book_ids = [book.id for book in paginated_books.items]

    inventory_map = {}

    if book_ids:

        inventory_query = select(inventory).where(inventory.c.book_id.in_(book_ids))

        result = await db.execute(inventory_query)

        inventory_map = {row["book_id"]: dict(row) for row in result.mappings().all()}

    # Merge catalog information with inventory
    items = []

    for book in paginated_books.items:

        quantities = inventory_map.get(
            book.id,
            {},
        )

        available = quantities.get(
            "available_quantity",
            0,
        )

        items.append(
            BookListResponse(
                **book.model_dump(),
                total_quantity=quantities.get("total_quantity", 0),
                available_quantity=available,
                borrowed_quantity=quantities.get("borrowed_quantity", 0),
                damaged_quantity=quantities.get("damaged_quantity", 0),
                lost_quantity=quantities.get("lost_quantity", 0),
                withdrawn_quantity=quantities.get("withdrawn_quantity", 0),
                is_available=(available > 0 and book.is_active),
            )
        )

    return PaginatedResponse[BookListResponse](
        items=items,
        total=paginated_books.total,
        page=paginated_books.page,
        page_size=paginated_books.page_size,
        total_pages=paginated_books.total_pages,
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
