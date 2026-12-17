from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import (
    ForeignKey,
    DateTime,
    Enum as SQLAlchemyEnum,
    Index,
    UniqueConstraint,
    CheckConstraint,
    func,
    text,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from db.base import Base

if TYPE_CHECKING:
    from models.borrowing import Borrowing
    from models.book_copy import BookCopy
    from models.user import User


class BorrowingItemStatus(str, Enum):

    BORROWED = "borrowed"

    RETURNED = "returned"


class BorrowingItem(Base):

    __tablename__ = "borrowing_items"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    borrowing_id: Mapped[int] = mapped_column(
        ForeignKey("borrowings.id"),
        nullable=False,
        index=True,
    )

    book_copy_id: Mapped[int] = mapped_column(
        ForeignKey("book_copies.id"),
        nullable=False,
        index=True,
    )

    status: Mapped[BorrowingItemStatus] = mapped_column(
        SQLAlchemyEnum(
            BorrowingItemStatus,
            name="borrowing_item_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=BorrowingItemStatus.BORROWED,
        server_default="borrowed",
        nullable=False,
    )

    returned_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    returned_to: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"),
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    borrowing: Mapped["Borrowing"] = relationship(
        "Borrowing",
        back_populates="items",
    )

    book_copy: Mapped["BookCopy"] = relationship(
        "BookCopy",
        lazy="selectin",
    )

    receiver: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[returned_to],
        lazy="selectin",
    )

    __table_args__ = (
        UniqueConstraint(
            "borrowing_id",
            "book_copy_id",
            name="uq_borrowing_item_copy",
        ),
        Index(
            "uq_active_borrowing_book_copy",
            "book_copy_id",
            unique=True,
            postgresql_where=text("status = 'borrowed'"),
        ),
        CheckConstraint(
            """
            (
                status = 'borrowed'
                AND returned_at IS NULL
                AND returned_to IS NULL
            )
            OR
            (
                status = 'returned'
                AND returned_at IS NOT NULL
                AND returned_to IS NOT NULL
            )
            """,
            name="ck_borrowing_item_return",
        ),
    )
