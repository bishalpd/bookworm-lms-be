from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from models.book_copy import BookCopyStatus
from schemas.user import UserCreatorResponse


class BookCopyCreate(BaseModel):

    book_id: int = Field(gt=0)
    branch_id: int = Field(gt=0)

    model_config = ConfigDict(extra="forbid")


class BookCopyBulkCreate(BookCopyCreate):

    quantity: int = Field(
        ge=1,
        le=500,
    )


class BookCopyUpdate(BaseModel):

    branch_id: int | None = Field(
        default=None,
        gt=0,
    )

    model_config = ConfigDict(extra="forbid")

    @field_validator("branch_id", mode="before")
    @classmethod
    def reject_null(cls, value):

        if value is None:
            raise ValueError("Branch ID cannot be null")

        return value


class BookCopyStatusUpdate(BaseModel):

    status: BookCopyStatus

    model_config = ConfigDict(extra="forbid")


class CopyBookResponse(BaseModel):

    id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class CopyBranchResponse(BaseModel):

    id: int
    name: str
    location: str

    model_config = ConfigDict(from_attributes=True)


class BookCopyResponse(BaseModel):

    id: int
    book_id: int
    branch_id: int

    accession_number: str
    status: BookCopyStatus

    book: CopyBookResponse
    branch: CopyBranchResponse

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BookCopyDetailResponse(BookCopyResponse):

    created_by: int | None = None
    creator: UserCreatorResponse | None = None


class BookCopyBulkResponse(BaseModel):

    book_id: int
    branch_id: int
    quantity: int
    copies: list[BookCopyResponse]


class InventoryQuantityResponse(BaseModel):

    total_quantity: int = 0
    available_quantity: int = 0
    borrowed_quantity: int = 0
    damaged_quantity: int = 0
    lost_quantity: int = 0
    withdrawn_quantity: int = 0


class BranchAvailabilityResponse(InventoryQuantityResponse):

    branch_id: int
    branch_name: str
    location: str
    is_active: bool


class BookAvailabilityResponse(InventoryQuantityResponse):

    book_id: int
    book_name: str

    branches: list[BranchAvailabilityResponse]
