from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi import HTTPException, status

from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings

from models.user import User
from models.branch import Branch
from models.book import Book

from models.book_copy import (
    BookCopy,
    BookCopyStatus,
)

from models.borrowing import (
    Borrowing,
    BorrowingStatus,
)

from models.borrowing_items import (
    BorrowingItem,
    BorrowingItemStatus,
)

from schemas.borrowing import (
    BorrowingCreate,
    BorrowingReturn,
    BorrowingResponse,
)
from sqlalchemy import select, func, or_
from schemas.response import PaginatedResponse

from utils.pagination import paginate


def generate_borrowing_number() -> str:

    return f"BW-BR-{uuid4().hex.upper()}"


def borrowing_query():

    return select(Borrowing).options(
        selectinload(Borrowing.member),
        selectinload(Borrowing.branch),
        selectinload(Borrowing.items)
        .selectinload(BorrowingItem.book_copy)
        .selectinload(BookCopy.book)
        .selectinload(Book.category),
        selectinload(Borrowing.items).selectinload(BorrowingItem.receiver),
    )


async def get_borrowing_or_404(
    borrowing_id: int,
    db: AsyncSession,
    member_id: int | None = None,
    for_update: bool = False,
) -> Borrowing:

    query = borrowing_query().where(Borrowing.id == borrowing_id)

    if member_id is not None:

        query = query.where(Borrowing.member_id == member_id)

    if for_update:

        query = query.with_for_update(of=Borrowing)

    query = query.execution_options(populate_existing=True)

    result = await db.execute(query)

    borrowing = result.scalar_one_or_none()

    if borrowing is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Borrowing not found",
        )

    return borrowing


async def count_outstanding_books(
    member_id: int,
    db: AsyncSession,
) -> int:

    query = (
        select(func.count(BorrowingItem.id))
        .join(
            Borrowing,
            Borrowing.id == BorrowingItem.borrowing_id,
        )
        .where(
            Borrowing.member_id == member_id,
            BorrowingItem.status == BorrowingItemStatus.BORROWED,
        )
    )

    return await db.scalar(query) or 0


async def validate_borrowing_branch(
    branch_id: int,
    db: AsyncSession,
) -> Branch:

    branch = await db.scalar(
        select(Branch)
        .where(
            Branch.id == branch_id,
            Branch.is_active.is_(True),
        )
        .with_for_update(
            read=True,
            of=Branch,
        )
    )

    if branch is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active branch not found",
        )

    return branch


async def allocate_available_copy(
    book_id: int,
    branch_id: int,
    db: AsyncSession,
) -> BookCopy:

    book = await db.scalar(
        select(Book)
        .where(
            Book.id == book_id,
            Book.is_active.is_(True),
        )
        .with_for_update(
            read=True,
            of=Book,
        )
    )

    if book is None:

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Active book {book_id} not found",
        )

    query = (
        select(BookCopy)
        .where(
            BookCopy.book_id == book_id,
            BookCopy.branch_id == branch_id,
            BookCopy.status == BookCopyStatus.AVAILABLE,
        )
        .order_by(BookCopy.id.asc())
        .limit(1)
        .with_for_update(
            skip_locked=True,
            of=BookCopy,
        )
    )

    book_copy = await db.scalar(query)

    if book_copy is None:

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"No available copy of '{book.name}' "
                "at the selected branch. Please try again."
            ),
        )

    return book_copy


async def create_borrowing(
    borrowing_data: BorrowingCreate,
    current_user: User,
    db: AsyncSession,
) -> BorrowingResponse:

    try:

        # 1. Lock the member record.
        # Prevent simultaneous requests from exceeding
        # the member's borrowing limit.

        member = await db.scalar(
            select(User)
            .where(
                User.id == current_user.id,
                User.is_active.is_(True),
            )
            .with_for_update(of=User)
        )

        if member is None:

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Member account is inactive",
            )

        # 2. Validate branch

        await validate_borrowing_branch(
            branch_id=borrowing_data.branch_id,
            db=db,
        )

        # 3. Check borrowing limit

        outstanding_books = await count_outstanding_books(
            member_id=member.id,
            db=db,
        )

        requested_books = len(borrowing_data.book_ids)

        if outstanding_books + requested_books > settings.MAX_BORROWED_BOOKS:

            remaining = max(
                0,
                settings.MAX_BORROWED_BOOKS - outstanding_books,
            )

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Borrowing limit exceeded. "
                    f"You can borrow {remaining} more books."
                ),
            )

        # 4. Allocate available physical copies

        allocated_copies = []

        for book_id in sorted(borrowing_data.book_ids):

            book_copy = await allocate_available_copy(
                book_id=book_id,
                branch_id=borrowing_data.branch_id,
                db=db,
            )

            allocated_copies.append(book_copy)

        # 5. Calculate due date

        now = datetime.now(timezone.utc)

        due_at = now + timedelta(days=settings.BORROWING_DURATION_DAYS)

        # 6. Create parent borrowing transaction

        borrowing = Borrowing(
            borrowing_number=generate_borrowing_number(),
            member_id=member.id,
            branch_id=borrowing_data.branch_id,
            borrowed_at=now,
            due_at=due_at,
            status=BorrowingStatus.BORROWED,
        )

        db.add(borrowing)

        await db.flush()

        # 7. Create borrowing items

        items = []

        for book_copy in allocated_copies:

            item = BorrowingItem(
                borrowing_id=borrowing.id,
                book_copy_id=book_copy.id,
                status=BorrowingItemStatus.BORROWED,
            )

            items.append(item)

            # Update physical inventory

            book_copy.status = BookCopyStatus.BORROWED

        db.add_all(items)

        await db.flush()

        # 8. Load complete borrowing response

        result = await get_borrowing_or_404(
            borrowing_id=borrowing.id,
            db=db,
        )

        response = BorrowingResponse.model_validate(result)

        # 9. Commit entire transaction

        await db.commit()

        return response

    except IntegrityError as exc:

        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=("Unable to complete borrowing " "due to a database conflict"),
        ) from exc

    except Exception:

        await db.rollback()

        raise


async def get_borrowings(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 10,
    member_id: int | None = None,
    branch_id: int | None = None,
    borrowing_status: BorrowingStatus | None = None,
    overdue_only: bool = False,
    search: str | None = None,
    outstanding_only: bool = False,
    has_returns: bool = False,
) -> PaginatedResponse[BorrowingResponse]:

    query = borrowing_query()

    if member_id is not None:

        query = query.where(Borrowing.member_id == member_id)

    if branch_id is not None:

        query = query.where(Borrowing.branch_id == branch_id)

    if borrowing_status is not None:

        query = query.where(Borrowing.status == borrowing_status)

    if overdue_only:

        query = query.where(
            Borrowing.due_at < func.now(),
            Borrowing.status.in_(
                [
                    BorrowingStatus.BORROWED,
                    BorrowingStatus.PARTIALLY_RETURNED,
                ]
            ),
        )

    if search and search.strip():

        search = search.strip()

        escaped_search = (
            search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        )

        search_term = f"%{escaped_search}%"

        conditions = [
            Borrowing.borrowing_number.ilike(
                search_term,
                escape="\\",
            )
        ]

        if search.isascii() and search.isdigit() and len(search) <= 10:
            numeric_id = int(search)

            if numeric_id <= 2147483647:
                conditions.append(Borrowing.id == numeric_id)

        query = query.where(or_(*conditions))

    query = query.order_by(
        Borrowing.borrowed_at.desc(),
        Borrowing.id.desc(),
    )
    if outstanding_only:
        query = query.where(
            Borrowing.items.any(BorrowingItem.status == BorrowingItemStatus.BORROWED)
        )

    if has_returns:
        query = query.where(
            Borrowing.items.any(BorrowingItem.status == BorrowingItemStatus.RETURNED)
        )

    return await paginate(
        db=db,
        query=query,
        schema=BorrowingResponse,
        page=page,
        page_size=page_size,
    )


async def return_books(
    borrowing_id: int,
    return_data: BorrowingReturn,
    current_user: User,
    db: AsyncSession,
) -> BorrowingResponse:

    try:

        # 1. Lock parent borrowing transaction

        member_id = current_user.id if current_user.role.name == "member" else None

        borrowing = await get_borrowing_or_404(
            borrowing_id=borrowing_id,
            db=db,
            member_id=member_id,
            for_update=True,
        )

        if borrowing.status == BorrowingStatus.RETURNED:

            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="All books have already been returned",
            )

        # 2. Retrieve and lock selected borrowing items

        query = (
            select(BorrowingItem)
            .where(
                BorrowingItem.borrowing_id == borrowing_id,
                BorrowingItem.id.in_(return_data.item_ids),
            )
            .order_by(BorrowingItem.id.asc())
            .with_for_update(of=BorrowingItem)
            .execution_options(populate_existing=True)
        )

        result = await db.scalars(query)

        items = result.all()

        if len(items) != len(return_data.item_ids):

            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=("One or more borrowing items " "were not found"),
            )

        # 3. Validate item statuses

        for item in items:

            if item.status == BorrowingItemStatus.RETURNED:

                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(f"Borrowing item {item.id} " "has already been returned"),
                )

        # 4. Retrieve and lock physical copies

        copy_ids = [item.book_copy_id for item in items]

        copies_result = await db.scalars(
            select(BookCopy)
            .where(BookCopy.id.in_(copy_ids))
            .order_by(BookCopy.id.asc())
            .with_for_update(of=BookCopy)
            .execution_options(populate_existing=True)
        )

        copy_map = {copy.id: copy for copy in copies_result.all()}

        now = datetime.now(timezone.utc)

        # 5. Update borrowing items and inventory

        for item in items:

            book_copy = copy_map.get(item.book_copy_id)

            if book_copy is None or book_copy.status != BookCopyStatus.BORROWED:

                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Physical copy status is inconsistent",
                )

            item.status = BorrowingItemStatus.RETURNED

            item.returned_at = now

            item.returned_to = current_user.id

            book_copy.status = BookCopyStatus.AVAILABLE

        await db.flush()

        # 6. Count remaining outstanding items

        outstanding = await db.scalar(
            select(func.count(BorrowingItem.id)).where(
                BorrowingItem.borrowing_id == borrowing_id,
                BorrowingItem.status == BorrowingItemStatus.BORROWED,
            )
        )

        # 7. Update parent borrowing status

        if outstanding == 0:

            borrowing.status = BorrowingStatus.RETURNED

            borrowing.completed_at = now

        else:

            borrowing.status = BorrowingStatus.PARTIALLY_RETURNED

        await db.flush()

        # 8. Prepare updated response

        updated = await get_borrowing_or_404(
            borrowing_id=borrowing_id,
            db=db,
        )

        response = BorrowingResponse.model_validate(updated)

        # 9. Commit entire transaction

        await db.commit()

        return response

    except IntegrityError as exc:

        await db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to complete return",
        ) from exc

    except Exception:

        await db.rollback()

        raise
