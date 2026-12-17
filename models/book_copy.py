from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    ForeignKey,
    DateTime,
    Enum as SQLAlchemyEnum,
    Index,
    func,
)

from sqlalchemy.orm import (
    Mapped,
    mapped_column,
    relationship,
)

from db.base import Base

if TYPE_CHECKING:
    from models.book import Book
    from models.branch import Branch
    from models.user import User


class BookCopyStatus(str, Enum):

    AVAILABLE = "available"
    BORROWED = "borrowed"
    DAMAGED = "damaged"
    LOST = "lost"
    WITHDRAWN = "withdrawn"


class BookCopy(Base):

    __tablename__ = "book_copies"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )

    book_id: Mapped[int] = mapped_column(
        ForeignKey("books.id"),
        nullable=False,
    )

    branch_id: Mapped[int] = mapped_column(
        ForeignKey("branches.id"),
        nullable=False,
    )

    accession_number: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        nullable=False,
    )

    status: Mapped[BookCopyStatus] = mapped_column(
        SQLAlchemyEnum(
            BookCopyStatus,
            name="book_copy_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=BookCopyStatus.AVAILABLE,
        server_default="available",
        nullable=False,
    )

    created_by: Mapped[int | None] = mapped_column(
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

    book: Mapped["Book"] = relationship(
        "Book",
        lazy="selectin",
    )

    branch: Mapped["Branch"] = relationship(
        "Branch",
        lazy="selectin",
    )

    creator: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[created_by],
    )

    __table_args__ = (
        Index(
            "ix_book_copies_book_branch_status",
            "book_id",
            "branch_id",
            "status",
        ),
        Index(
            "ix_book_copies_branch_id",
            "branch_id",
        ),
    )
