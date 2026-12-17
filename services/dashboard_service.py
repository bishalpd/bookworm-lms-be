from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings

from models.borrowing import Borrowing

from models.borrowing_items import (
    BorrowingItem,
    BorrowingItemStatus,
)

from schemas.dashboard import MemberDashboardResponse


async def get_member_dashboard(
    member_id: int,
    db: AsyncSession,
) -> MemberDashboardResponse:

    query = (
        select(
            # Total books borrowed throughout history
            func.count(BorrowingItem.id).label("total_borrowed_books"),
            # Currently borrowed books
            func.count(BorrowingItem.id)
            .filter(BorrowingItem.status == BorrowingItemStatus.BORROWED)
            .label("currently_borrowed_books"),
            # Successfully returned books
            func.count(BorrowingItem.id)
            .filter(BorrowingItem.status == BorrowingItemStatus.RETURNED)
            .label("total_returned_books"),
            # Overdue books
            func.count(BorrowingItem.id)
            .filter(
                BorrowingItem.status == BorrowingItemStatus.BORROWED,
                Borrowing.due_at < func.now(),
            )
            .label("total_overdue_books"),
            # Total borrowing transactions
            func.count(func.distinct(Borrowing.id)).label(
                "total_borrowing_transactions"
            ),
        )
        .select_from(Borrowing)
        .outerjoin(
            BorrowingItem,
            BorrowingItem.borrowing_id == Borrowing.id,
        )
        .where(Borrowing.member_id == member_id)
    )

    result = await db.execute(query)

    statistics = result.mappings().one()

    total_borrowed = statistics["total_borrowed_books"]

    currently_borrowed = statistics["currently_borrowed_books"]

    total_returned = statistics["total_returned_books"]

    total_overdue = statistics["total_overdue_books"]

    total_transactions = statistics["total_borrowing_transactions"]

    # Calculate remaining borrowing limit

    max_borrowed_books = settings.MAX_BORROWED_BOOKS

    remaining_borrowing_limit = max(
        0,
        max_borrowed_books - currently_borrowed,
    )

    # Calculate chart percentages

    borrowed_percentage = 0.0
    returned_percentage = 0.0

    if total_borrowed > 0:

        borrowed_percentage = round(
            (currently_borrowed / total_borrowed) * 100,
            2,
        )

        returned_percentage = round(
            (total_returned / total_borrowed) * 100,
            2,
        )

    return MemberDashboardResponse(
        total_borrowed_books=total_borrowed,
        currently_borrowed_books=currently_borrowed,
        total_returned_books=total_returned,
        total_overdue_books=total_overdue,
        total_borrowing_transactions=total_transactions,
        max_borrowed_books=max_borrowed_books,
        remaining_borrowing_limit=remaining_borrowing_limit,
        borrowed_percentage=borrowed_percentage,
        returned_percentage=returned_percentage,
    )
