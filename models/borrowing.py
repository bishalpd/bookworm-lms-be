from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    ForeignKey,
    DateTime,
    Enum as SQLAlchemyEnum,
    Index,
    CheckConstraint,
    func,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from db.base import Base

if TYPE_CHECKING:
    from models.user import User
    from models.branch import Branch
    from models.borrowing_item import BorrowingItem


class BorrowingStatus(str, Enum):

    BORROWED = "borrowed"

    PARTIALLY_RETURNED = "partially_returned"

    RETURNED = "returned"


class Borrowing(Base):

    __tablename__ = "borrowings"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    borrowing_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    member_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )

    branch_id: Mapped[int] = mapped_column(
        ForeignKey("branches.id"),
        nullable=False,
    )

    status: Mapped[BorrowingStatus] = mapped_column(
        SQLAlchemyEnum(
            BorrowingStatus,
            name="borrowing_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=BorrowingStatus.BORROWED,
        server_default="borrowed",
        nullable=False,
    )

    borrowed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    due_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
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

    member: Mapped["User"] = relationship(
        "User",
        foreign_keys=[member_id],
        lazy="selectin",
    )

    branch: Mapped["Branch"] = relationship(
        "Branch",
        lazy="selectin",
    )

    items: Mapped[list["BorrowingItem"]] = relationship(
        "BorrowingItem",
        back_populates="borrowing",
        lazy="selectin",
    )

    __table_args__ = (
        Index(
            "ix_borrowings_member_status",
            "member_id",
            "status",
        ),
        Index(
            "ix_borrowings_branch_status",
            "branch_id",
            "status",
        ),
        Index(
            "ix_borrowings_due_at",
            "due_at",
        ),
        CheckConstraint(
            "due_at >= borrowed_at",
            name="ck_borrowings_due_date",
        ),
    )
