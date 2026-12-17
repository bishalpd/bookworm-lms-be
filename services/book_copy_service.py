from typing import Literal
from uuid import uuid4

from fastapi import HTTPException, status

from sqlalchemy import select, or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from models.book import Book
from models.branch import Branch
from models.user import User

from models.book_copy import (
    BookCopy,
    BookCopyStatus,
)

from schemas.book_copy import (
    BookCopyCreate,
    BookCopyBulkCreate,
    BookCopyUpdate,
    BookCopyResponse,
    BookCopyBulkResponse,
    BranchAvailabilityResponse,
    BookAvailabilityResponse,
    InventoryQuantityResponse,
)

from utils.pagination import paginate


def generate_accession_number() -> str:

    return f"BW-{uuid4().hex.upper()}"


async def validate_book(
    book_id: int,
    db: AsyncSession,
) -> Book:

    book = await db.get(Book, book_id)

    if book is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )

    if not book.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected book is inactive",
        )

    return book


async def validate_branch(
    branch_id: int,
    db: AsyncSession,
) -> Branch:

    branch = await db.get(Branch, branch_id)

    if branch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Branch not found",
        )

    if not branch.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Selected branch is inactive",
        )

    return branch


async def get_copy_or_404(
    copy_id: int,
    db: AsyncSession,
    for_update: bool = False,
) -> BookCopy:

    query = (
        select(BookCopy)
        .options(
            selectinload(BookCopy.book),
            selectinload(BookCopy.branch),
            selectinload(BookCopy.creator).selectinload(User.role),
        )
        .where(BookCopy.id == copy_id)
    )

    if for_update:
        query = query.with_for_update()

    copy = await db.scalar(query)

    if copy is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book copy not found",
        )

    return copy


async def commit_copy_changes(
    db: AsyncSession,
):

    try:
        await db.commit()

    except IntegrityError as exc:

        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Book copy data conflicts with an existing record",
        ) from exc


async def get_book_copies(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    search: str | None = None,
    book_id: int | None = None,
    branch_id: int | None = None,
    copy_status: BookCopyStatus | None = None,
    sort_by: Literal[
        "id",
        "accession_number",
        "created_at",
    ] = "created_at",
    sort_order: Literal[
        "asc",
        "desc",
    ] = "desc",
):

    query = select(BookCopy).options(
        selectinload(BookCopy.book),
        selectinload(BookCopy.branch),
    )

    if book_id is not None:

        query = query.where(BookCopy.book_id == book_id)

    if branch_id is not None:

        query = query.where(BookCopy.branch_id == branch_id)

    if copy_status is not None:

        query = query.where(BookCopy.status == copy_status)

    if search and search.strip():

        escaped_search = (
            search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        search_term = f"%{escaped_search}%"

        query = query.where(
            or_(
                BookCopy.accession_number.ilike(
                    search_term,
                    escape="\\",
                ),
                BookCopy.book.has(
                    Book.name.ilike(
                        search_term,
                        escape="\\",
                    )
                ),
                BookCopy.branch.has(
                    Branch.name.ilike(
                        search_term,
                        escape="\\",
                    )
                ),
            )
        )

    sort_columns = {
        "id": BookCopy.id,
        "accession_number": BookCopy.accession_number,
        "created_at": BookCopy.created_at,
    }

    sort_column = sort_columns[sort_by]

    if sort_order == "asc":

        query = query.order_by(
            sort_column.asc(),
            BookCopy.id.asc(),
        )

    else:

        query = query.order_by(
            sort_column.desc(),
            BookCopy.id.desc(),
        )

    return await paginate(
        db=db,
        query=query,
        schema=BookCopyResponse,
        page=page,
        page_size=page_size,
    )


async def create_book_copy(
    copy_data: BookCopyCreate,
    current_user: User,
    db: AsyncSession,
) -> BookCopy:

    await validate_book(
        book_id=copy_data.book_id,
        db=db,
    )

    await validate_branch(
        branch_id=copy_data.branch_id,
        db=db,
    )

    new_copy = BookCopy(
        book_id=copy_data.book_id,
        branch_id=copy_data.branch_id,
        accession_number=generate_accession_number(),
        status=BookCopyStatus.AVAILABLE,
        created_by=current_user.id,
    )

    db.add(new_copy)

    await commit_copy_changes(db)

    await db.refresh(new_copy)

    return await get_copy_or_404(
        copy_id=new_copy.id,
        db=db,
    )


async def create_book_copies_bulk(
    copy_data: BookCopyBulkCreate,
    current_user: User,
    db: AsyncSession,
) -> BookCopyBulkResponse:

    await validate_book(
        book_id=copy_data.book_id,
        db=db,
    )

    await validate_branch(
        branch_id=copy_data.branch_id,
        db=db,
    )

    copies = [
        BookCopy(
            book_id=copy_data.book_id,
            branch_id=copy_data.branch_id,
            accession_number=generate_accession_number(),
            status=BookCopyStatus.AVAILABLE,
            created_by=current_user.id,
        )
        for _ in range(copy_data.quantity)
    ]

    db.add_all(copies)

    await commit_copy_changes(db)

    copy_ids = [copy.id for copy in copies]

    result = await db.scalars(
        select(BookCopy)
        .options(
            selectinload(BookCopy.book),
            selectinload(BookCopy.branch),
        )
        .where(BookCopy.id.in_(copy_ids))
        .order_by(BookCopy.id.asc())
    )

    created_copies = result.all()

    return BookCopyBulkResponse(
        book_id=copy_data.book_id,
        branch_id=copy_data.branch_id,
        quantity=len(created_copies),
        copies=[BookCopyResponse.model_validate(copy) for copy in created_copies],
    )


async def update_book_copy(
    copy_id: int,
    copy_data: BookCopyUpdate,
    db: AsyncSession,
) -> BookCopy:

    copy = await get_copy_or_404(
        copy_id=copy_id,
        db=db,
        for_update=True,
    )

    update_data = copy_data.model_dump(exclude_unset=True)

    if not update_data:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No fields provided for update",
        )

    if copy.status != BookCopyStatus.AVAILABLE:

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only available copies can be transferred",
        )

    if "branch_id" in update_data:

        await validate_branch(
            branch_id=update_data["branch_id"],
            db=db,
        )

        copy.branch_id = update_data["branch_id"]

    await commit_copy_changes(db)

    await db.refresh(copy)

    return await get_copy_or_404(
        copy_id=copy.id,
        db=db,
    )


async def update_book_copy_status(
    copy_id: int,
    new_status: BookCopyStatus,
    db: AsyncSession,
) -> BookCopy:

    copy = await get_copy_or_404(
        copy_id=copy_id,
        db=db,
        for_update=True,
    )

    if copy.status == BookCopyStatus.BORROWED:

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Borrowed copies must be processed through the return workflow",
        )

    if new_status == BookCopyStatus.BORROWED:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Use the borrowing API to borrow a book",
        )

    if new_status == BookCopyStatus.AVAILABLE:

        await validate_book(
            book_id=copy.book_id,
            db=db,
        )

        await validate_branch(
            branch_id=copy.branch_id,
            db=db,
        )

    copy.status = new_status

    await commit_copy_changes(db)

    await db.refresh(copy)

    return await get_copy_or_404(
        copy_id=copy.id,
        db=db,
    )


async def delete_book_copy(
    copy_id: int,
    db: AsyncSession,
) -> None:

    await update_book_copy_status(
        copy_id=copy_id,
        new_status=BookCopyStatus.WITHDRAWN,
        db=db,
    )


async def get_book_availability(
    book_id: int,
    db: AsyncSession,
    branch_id: int | None = None,
    active_only: bool = True,
) -> BookAvailabilityResponse:

    book = await db.get(Book, book_id)

    if book is None or (active_only and not book.is_active):

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Book not found",
        )

    query = (
        select(
            Branch.id.label("branch_id"),
            Branch.name.label("branch_name"),
            Branch.location.label("location"),
            Branch.is_active.label("is_active"),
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
        )
        .join(
            BookCopy,
            BookCopy.branch_id == Branch.id,
        )
        .where(BookCopy.book_id == book_id)
        .group_by(
            Branch.id,
            Branch.name,
            Branch.location,
            Branch.is_active,
        )
        .order_by(Branch.name.asc())
    )

    if active_only:

        query = query.where(Branch.is_active.is_(True))

    if branch_id is not None:

        query = query.where(Branch.id == branch_id)

    result = await db.execute(query)

    rows = result.mappings().all()

    branches = [BranchAvailabilityResponse.model_validate(dict(row)) for row in rows]

    quantity_fields = InventoryQuantityResponse.model_fields

    totals = {
        field: sum(getattr(branch, field) for branch in branches)
        for field in quantity_fields
    }

    return BookAvailabilityResponse(
        book_id=book.id,
        book_name=book.name,
        branches=branches,
        **totals,
    )
