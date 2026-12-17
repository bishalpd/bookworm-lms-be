from datetime import datetime, timezone

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    field_validator,
    computed_field,
)

from models.borrowing import BorrowingStatus
from models.borrowing_items import BorrowingItemStatus

# -------------------------
# Request schemas
# -------------------------


class BorrowingCreate(BaseModel):

    branch_id: PositiveInt

    book_ids: list[PositiveInt] = Field(
        min_length=1,
        max_length=100,
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("book_ids")
    @classmethod
    def validate_book_ids(cls, value):

        if len(value) != len(set(value)):

            raise ValueError("Duplicate book IDs are not allowed")

        return value


class BorrowingReturn(BaseModel):

    item_ids: list[PositiveInt] = Field(
        min_length=1,
        max_length=100,
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("item_ids")
    @classmethod
    def validate_item_ids(cls, value):

        if len(value) != len(set(value)):

            raise ValueError("Duplicate item IDs are not allowed")

        return value


# -------------------------
# Nested response schemas
# -------------------------


class BorrowingMemberResponse(BaseModel):

    id: int
    name: str
    username: str

    model_config = ConfigDict(from_attributes=True)


class BorrowingBranchResponse(BaseModel):

    id: int
    name: str
    location: str

    model_config = ConfigDict(from_attributes=True)


class BorrowingBookResponse(BaseModel):

    id: int
    name: str
    language: str
    category: BorrowingCategoryResponse
    model_config = ConfigDict(from_attributes=True)


class BorrowingCopyResponse(BaseModel):

    id: int
    accession_number: str
    book: BorrowingBookResponse

    model_config = ConfigDict(from_attributes=True)


class ReturnReceiverResponse(BaseModel):

    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# Borrowing item response
# -------------------------


class BorrowingItemResponse(BaseModel):

    id: int

    book_copy_id: int

    book_copy: BorrowingCopyResponse

    status: BorrowingItemStatus

    returned_at: datetime | None

    returned_to: int | None

    receiver: ReturnReceiverResponse | None

    model_config = ConfigDict(from_attributes=True)


# -------------------------
# Borrowing response
# -------------------------


class BorrowingResponse(BaseModel):

    id: int

    borrowing_number: str

    member_id: int

    branch_id: int

    member: BorrowingMemberResponse

    branch: BorrowingBranchResponse

    status: BorrowingStatus

    borrowed_at: datetime

    due_at: datetime

    completed_at: datetime | None

    items: list[BorrowingItemResponse]

    created_at: datetime

    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def total_books(self) -> int:

        return len(self.items)

    @computed_field
    @property
    def returned_books(self) -> int:

        return sum(item.status == BorrowingItemStatus.RETURNED for item in self.items)

    @computed_field
    @property
    def outstanding_books(self) -> int:

        return self.total_books - self.returned_books

    @computed_field
    @property
    def is_overdue(self) -> bool:

        return self.outstanding_books > 0 and self.due_at < datetime.now(timezone.utc)


class BorrowingCategoryResponse(BaseModel):
    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)
