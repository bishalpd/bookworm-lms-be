from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone


from core.config import settings
from models.user import User
from models.role import Role
from models.book import Book
from models.book_copy import BookCopy, BookCopyStatus
from models.branch import Branch
from models.borrowing import Borrowing

from models.borrowing_items import (
    BorrowingItem,
    BorrowingItemStatus,
)

from schemas.dashboard import (
    MemberDashboardResponse,
    AdminDashboardSummary,
    AdminBorrowingStatistics,
    DashboardOverdueBorrower,
    DashboardAdminResponse,
    DashboardBranchResponse,
    AdminDashboardResponse,
)


async def get_admin_summary(
    db: AsyncSession,
) -> AdminDashboardSummary:

    query = select(
        # Total active users
        select(func.count(User.id))
        .where(User.is_active.is_(True))
        .scalar_subquery()
        .label("total_users"),
        # Total active members
        select(func.count(User.id))
        .join(Role, User.role_id == Role.id)
        .where(
            Role.name == "member",
            User.is_active.is_(True),
        )
        .scalar_subquery()
        .label("total_members"),
        # Total active administrators
        select(func.count(User.id))
        .join(Role, User.role_id == Role.id)
        .where(
            Role.name == "admin",
            User.is_active.is_(True),
        )
        .scalar_subquery()
        .label("total_admins"),
        # Total active book titles
        select(func.count(Book.id))
        .where(Book.is_active.is_(True))
        .scalar_subquery()
        .label("total_books"),
        # Total physical book copies
        select(func.count(BookCopy.id))
        .where(BookCopy.status != BookCopyStatus.WITHDRAWN)
        .scalar_subquery()
        .label("total_book_copies"),
        # Available copies from active books and branches
        select(func.count(BookCopy.id))
        .join(Book, BookCopy.book_id == Book.id)
        .join(Branch, BookCopy.branch_id == Branch.id)
        .where(
            BookCopy.status == BookCopyStatus.AVAILABLE,
            Book.is_active.is_(True),
            Branch.is_active.is_(True),
        )
        .scalar_subquery()
        .label("available_book_copies"),
        # Total active branches
        select(func.count(Branch.id))
        .where(Branch.is_active.is_(True))
        .scalar_subquery()
        .label("total_branches"),
        # Total unique overdue members
        select(func.count(func.distinct(Borrowing.member_id)))
        .select_from(Borrowing)
        .join(
            BorrowingItem,
            BorrowingItem.borrowing_id == Borrowing.id,
        )
        .where(
            Borrowing.due_at < func.now(),
            BorrowingItem.status == BorrowingItemStatus.BORROWED,
        )
        .scalar_subquery()
        .label("total_overdue_borrowers"),
    )

    result = await db.execute(query)

    statistics = result.mappings().one()

    return AdminDashboardSummary(**statistics)


async def get_admin_borrowing_statistics(
    db: AsyncSession,
) -> AdminBorrowingStatistics:

    query = (
        select(
            func.count(BorrowingItem.id).label("total_borrowed_books"),
            func.count(BorrowingItem.id)
            .filter(BorrowingItem.status == BorrowingItemStatus.BORROWED)
            .label("currently_borrowed_books"),
            func.count(BorrowingItem.id)
            .filter(BorrowingItem.status == BorrowingItemStatus.RETURNED)
            .label("total_returned_books"),
            func.count(BorrowingItem.id)
            .filter(
                BorrowingItem.status == BorrowingItemStatus.BORROWED,
                Borrowing.due_at < func.now(),
            )
            .label("total_overdue_books"),
            func.count(func.distinct(Borrowing.id)).label(
                "total_borrowing_transactions"
            ),
        )
        .select_from(Borrowing)
        .outerjoin(
            BorrowingItem,
            BorrowingItem.borrowing_id == Borrowing.id,
        )
    )

    result = await db.execute(query)

    statistics = result.mappings().one()

    currently_borrowed = statistics["currently_borrowed_books"]

    total_returned = statistics["total_returned_books"]

    chart_total = currently_borrowed + total_returned

    borrowed_percentage = 0.0
    returned_percentage = 0.0

    if chart_total > 0:

        borrowed_percentage = round(
            currently_borrowed / chart_total * 100,
            2,
        )

        returned_percentage = round(
            total_returned / chart_total * 100,
            2,
        )

    return AdminBorrowingStatistics(
        **statistics,
        borrowed_percentage=borrowed_percentage,
        returned_percentage=returned_percentage,
    )


async def get_dashboard_overdue_borrowers(
    db: AsyncSession,
    limit: int = 5,
) -> list[DashboardOverdueBorrower]:

    now = datetime.now(timezone.utc)

    query = (
        select(
            Borrowing.id.label("borrowing_id"),
            Borrowing.borrowing_number,
            Borrowing.member_id,
            User.name.label("member_name"),
            Borrowing.branch_id,
            Branch.name.label("branch_name"),
            Borrowing.due_at,
            func.count(BorrowingItem.id).label("overdue_books"),
        )
        .select_from(Borrowing)
        .join(
            User,
            Borrowing.member_id == User.id,
        )
        .join(
            Branch,
            Borrowing.branch_id == Branch.id,
        )
        .join(
            BorrowingItem,
            BorrowingItem.borrowing_id == Borrowing.id,
        )
        .where(
            Borrowing.due_at < now,
            BorrowingItem.status == BorrowingItemStatus.BORROWED,
        )
        .group_by(
            Borrowing.id,
            Borrowing.borrowing_number,
            Borrowing.member_id,
            User.name,
            Borrowing.branch_id,
            Branch.name,
            Borrowing.due_at,
        )
        .order_by(
            Borrowing.due_at.asc(),
            Borrowing.id.asc(),
        )
        .limit(limit)
    )

    result = await db.execute(query)

    rows = result.mappings().all()

    return [
        DashboardOverdueBorrower(
            **row,
            overdue_days=max(
                0,
                (now - row["due_at"]).days,
            ),
        )
        for row in rows
    ]


async def get_dashboard_admins(
    db: AsyncSession,
    limit: int = 5,
) -> list[DashboardAdminResponse]:

    query = (
        select(User)
        .join(Role, User.role_id == Role.id)
        .where(Role.name == "admin")
        .order_by(
            User.is_active.desc(),
            User.id.asc(),
        )
        .limit(limit)
    )

    result = await db.execute(query)

    admins = result.scalars().all()

    return [DashboardAdminResponse.model_validate(admin) for admin in admins]


async def get_dashboard_branches(
    db: AsyncSession,
    limit: int = 5,
) -> list[DashboardBranchResponse]:

    query = (
        select(Branch)
        .where(Branch.is_active.is_(True))
        .order_by(
            Branch.name.asc(),
            Branch.id.asc(),
        )
        .limit(limit)
    )

    result = await db.execute(query)

    branches = result.scalars().all()

    return [DashboardBranchResponse.model_validate(branch) for branch in branches]


async def get_admin_dashboard(
    db: AsyncSession,
    overdue_limit: int = 5,
    admin_limit: int = 5,
    branch_limit: int = 5,
) -> AdminDashboardResponse:

    summary = await get_admin_summary(db)

    borrowing_statistics = await get_admin_borrowing_statistics(db)

    overdue_borrowers = await get_dashboard_overdue_borrowers(
        db=db,
        limit=overdue_limit,
    )

    admins = await get_dashboard_admins(
        db=db,
        limit=admin_limit,
    )

    branches = await get_dashboard_branches(
        db=db,
        limit=branch_limit,
    )

    return AdminDashboardResponse(
        summary=summary,
        borrowing_statistics=borrowing_statistics,
        overdue_borrowers=overdue_borrowers,
        admins=admins,
        branches=branches,
    )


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
